"""
A2A 异步任务管理器
支持长时间运行任务和进度反馈
"""

import time
import uuid
import asyncio
from typing import Dict, Any, Optional, Callable, List
from dataclasses import dataclass, field
from enum import Enum


class TaskStatus(Enum):
    """任务状态"""
    PENDING = "pending"      # 等待执行
    RUNNING = "running"      # 正在执行
    COMPLETED = "completed"  # 已完成
    FAILED = "failed"        # 失败
    CANCELLED = "cancelled"  # 已取消


@dataclass
class AsyncTask:
    """异步任务"""
    # 基本信息
    task_id: str
    method: str
    params: Dict[str, Any]
    sender_did: str
    receiver_did: str
    
    # 状态信息
    status: TaskStatus = TaskStatus.PENDING
    progress: float = 0.0  # 0.0 - 1.0
    progress_message: str = ""
    result: Optional[Any] = None
    error: Optional[str] = None
    
    # 时间戳
    created_at: float = field(default_factory=time.time)
    started_at: Optional[float] = None
    completed_at: Optional[float] = None
    
    # Safe-A2A 增强
    trust_score_required: float = 0.5
    trust_score_actual: float = 0.0
    security_checks_passed: bool = False
    
    def get_duration(self) -> Optional[float]:
        """获取任务执行时长（秒）"""
        if self.started_at is None:
            return None
        end_time = self.completed_at or time.time()
        return end_time - self.started_at
    
    def is_finished(self) -> bool:
        """任务是否已结束"""
        return self.status in [TaskStatus.COMPLETED, TaskStatus.FAILED, TaskStatus.CANCELLED]


class A2AAsyncTaskManager:
    """
    A2A 异步任务管理器
    
    功能：
    1. 提交和管理异步任务
    2. 实时进度更新（支持 SSE）
    3. 任务取消和重试
    4. 集成 Safe-A2A 的信任和安全检查
    """
    
    def __init__(
        self, 
        protocol_handler=None,
        trust_system=None,
        safety_filter=None
    ):
        """
        初始化异步任务管理器
        
        Args:
            protocol_handler: A2A 协议处理器
            trust_system: 信任系统（Safe-A2A）
            safety_filter: 安全过滤器（Safe-A2A）
        """
        self.protocol = protocol_handler
        self.trust_system = trust_system
        self.safety_filter = safety_filter
        
        # 任务存储
        self.tasks: Dict[str, AsyncTask] = {}
        
        # 进度回调
        self.progress_callbacks: Dict[str, List[Callable]] = {}
        
        # 任务执行器（方法名 -> 执行函数）
        self.executors: Dict[str, Callable] = {}
        
        # 统计信息
        self.stats = {
            "total_tasks": 0,
            "completed_tasks": 0,
            "failed_tasks": 0,
            "cancelled_tasks": 0,
            "average_duration": 0.0
        }
    
    def register_executor(self, method: str, executor: Callable):
        """
        注册任务执行器
        
        Args:
            method: 方法名
            executor: 执行函数（可以是同步或异步函数）
        """
        self.executors[method] = executor
    
    async def submit_task(
        self,
        method: str,
        params: Dict[str, Any],
        sender_did: str,
        receiver_did: str,
        trust_score: float = 0.5
    ) -> str:
        """
        提交异步任务
        
        Args:
            method: 方法名
            params: 参数
            sender_did: 发送者 DID
            receiver_did: 接收者 DID
            trust_score: 实际信任评分
        
        Returns:
            任务 ID
        """
        task_id = str(uuid.uuid4())
        
        # 创建任务
        task = AsyncTask(
            task_id=task_id,
            method=method,
            params=params,
            sender_did=sender_did,
            receiver_did=receiver_did,
            trust_score_actual=trust_score
        )
        
        # 安全检查
        if self.trust_system:
            task.trust_score_required = 0.5  # 可配置
            if trust_score < task.trust_score_required:
                task.status = TaskStatus.FAILED
                task.error = f"Trust score too low: {trust_score}"
                self.tasks[task_id] = task
                return task_id
        
        self.tasks[task_id] = task
        self.stats["total_tasks"] += 1
        
        # 异步执行任务
        asyncio.create_task(self._execute_task(task))
        
        return task_id
    
    async def _execute_task(self, task: AsyncTask):
        """
        执行任务（内部方法）
        
        Args:
            task: 任务对象
        """
        task.status = TaskStatus.RUNNING
        task.started_at = time.time()
        
        # 发送初始进度
        await self._send_progress_update(task, 0.0, "Task started")
        
        try:
            # 检查是否有注册的执行器
            if task.method not in self.executors:
                raise ValueError(f"No executor registered for method: {task.method}")
            
            executor = self.executors[task.method]
            
            # 执行任务（支持同步和异步）
            if asyncio.iscoroutinefunction(executor):
                result = await executor(task.params, self._create_progress_callback(task))
            else:
                result = executor(task.params, self._create_progress_callback(task))
            
            # 任务完成
            task.status = TaskStatus.COMPLETED
            task.completed_at = time.time()
            task.progress = 1.0
            task.result = result
            
            self.stats["completed_tasks"] += 1
            await self._send_progress_update(task, 1.0, "Task completed")
            
        except asyncio.CancelledError:
            # 任务被取消
            task.status = TaskStatus.CANCELLED
            task.completed_at = time.time()
            task.error = "Task cancelled"
            
            self.stats["cancelled_tasks"] += 1
            await self._send_progress_update(task, task.progress, "Task cancelled")
            
        except Exception as e:
            # 任务失败
            task.status = TaskStatus.FAILED
            task.completed_at = time.time()
            task.error = str(e)
            
            self.stats["failed_tasks"] += 1
            await self._send_progress_update(task, task.progress, f"Task failed: {str(e)}")
        
        # 更新平均执行时长
        self._update_average_duration()
    
    def _create_progress_callback(self, task: AsyncTask) -> Callable:
        """
        创建进度回调函数
        
        Args:
            task: 任务对象
        
        Returns:
            进度更新函数
        """
        async def update_progress(progress: float, message: str = ""):
            """更新任务进度"""
            task.progress = max(0.0, min(1.0, progress))
            task.progress_message = message
            await self._send_progress_update(task, progress, message)
        
        return update_progress
    
    async def _send_progress_update(self, task: AsyncTask, progress: float, message: str):
        """
        发送进度更新
        
        Args:
            task: 任务对象
            progress: 进度（0.0-1.0）
            message: 进度消息
        """
        # 构造进度消息（A2A 标准）
        if self.protocol:
            from .a2a_protocol import A2AMessage
            
            progress_message = A2AMessage(
                method="task.progress",
                params={
                    "task_id": task.task_id,
                    "progress": progress,
                    "message": message,
                    "status": task.status.value
                },
                sender_id=task.receiver_did,
                receiver_id=task.sender_did
            )
        else:
            progress_message = {
                "task_id": task.task_id,
                "progress": progress,
                "message": message,
                "status": task.status.value
            }
        
        # 触发进度回调
        if task.task_id in self.progress_callbacks:
            for callback in self.progress_callbacks[task.task_id]:
                try:
                    if asyncio.iscoroutinefunction(callback):
                        await callback(progress_message)
                    else:
                        callback(progress_message)
                except Exception as e:
                    print(f"Progress callback error: {e}")
    
    def get_task_status(self, task_id: str) -> Optional[AsyncTask]:
        """
        获取任务状态
        
        Args:
            task_id: 任务 ID
        
        Returns:
            任务对象，如果不存在则返回 None
        """
        return self.tasks.get(task_id)
    
    async def cancel_task(self, task_id: str) -> bool:
        """
        取消任务
        
        Args:
            task_id: 任务 ID
        
        Returns:
            是否成功
        """
        task = self.tasks.get(task_id)
        if not task:
            return False
        
        if task.is_finished():
            return False  # 已完成的任务无法取消
        
        task.status = TaskStatus.CANCELLED
        task.completed_at = time.time()
        task.error = "Task cancelled by user"
        
        self.stats["cancelled_tasks"] += 1
        
        # 发送取消通知
        await self._send_progress_update(task, task.progress, "Task cancelled")
        
        return True
    
    async def retry_task(self, task_id: str) -> Optional[str]:
        """
        重试任务
        
        Args:
            task_id: 任务 ID
        
        Returns:
            新的任务 ID，如果失败则返回 None
        """
        task = self.tasks.get(task_id)
        if not task:
            return None
        
        # 创建新任务
        new_task_id = await self.submit_task(
            method=task.method,
            params=task.params,
            sender_did=task.sender_did,
            receiver_did=task.receiver_did,
            trust_score=task.trust_score_actual
        )
        
        return new_task_id
    
    def register_progress_callback(
        self, 
        task_id: str, 
        callback: Callable
    ):
        """
        注册进度回调
        
        Args:
            task_id: 任务 ID
            callback: 回调函数
        """
        if task_id not in self.progress_callbacks:
            self.progress_callbacks[task_id] = []
        self.progress_callbacks[task_id].append(callback)
    
    def list_tasks(
        self,
        status: Optional[TaskStatus] = None,
        sender_did: Optional[str] = None
    ) -> List[AsyncTask]:
        """
        列出任务
        
        Args:
            status: 状态过滤
            sender_did: 发送者过滤
        
        Returns:
            任务列表
        """
        tasks = list(self.tasks.values())
        
        if status:
            tasks = [t for t in tasks if t.status == status]
        
        if sender_did:
            tasks = [t for t in tasks if t.sender_did == sender_did]
        
        # 按创建时间排序（最新的在前）
        tasks.sort(key=lambda t: t.created_at, reverse=True)
        
        return tasks
    
    def cleanup_old_tasks(self, max_age: float = 3600):
        """
        清理旧任务
        
        Args:
            max_age: 最大年龄（秒），默认 1 小时
        """
        current_time = time.time()
        task_ids_to_remove = []
        
        for task_id, task in self.tasks.items():
            if task.is_finished() and (current_time - task.created_at) > max_age:
                task_ids_to_remove.append(task_id)
        
        for task_id in task_ids_to_remove:
            del self.tasks[task_id]
            if task_id in self.progress_callbacks:
                del self.progress_callbacks[task_id]
    
    def get_stats(self) -> Dict[str, Any]:
        """获取统计信息"""
        return {
            **self.stats,
            "pending_tasks": len([t for t in self.tasks.values() if t.status == TaskStatus.PENDING]),
            "running_tasks": len([t for t in self.tasks.values() if t.status == TaskStatus.RUNNING]),
        }
    
    def _update_average_duration(self):
        """更新平均执行时长"""
        finished_tasks = [
            t for t in self.tasks.values()
            if t.is_finished() and t.get_duration() is not None
        ]
        
        if finished_tasks:
            total_duration = sum(t.get_duration() for t in finished_tasks)
            self.stats["average_duration"] = total_duration / len(finished_tasks)




