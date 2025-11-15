"""
场景加载器 - 从JSON文件加载场景配置并创建智能体
支持详细的角色定义、自定义系统提示词和丰富的交互场景
"""

import json
from typing import Dict, List, Optional, Any, Tuple
from dataclasses import dataclass
from pathlib import Path

from agent import Agent, AgentConfig
from agents.agent_card import Capability, CapabilityCertificateManager
from blockchain.chain import Blockchain
from agents.trust_manager import TrustManager
from protocols.did_manager import DIDManager
from protocols.service_registry import A2AServiceRegistry


@dataclass
class AgentRoleConfig:
    """智能体角色配置"""
    agent_id: str
    name: str
    role: str
    description: str
    capabilities: List[Dict[str, str]]
    init_trust: float
    behavior_profile: str
    custom_system_prompt: Optional[str] = None
    security_rules: Optional[List[str]] = None


@dataclass
class InteractionRound:
    """交互轮次配置"""
    phase: str
    round_num: int
    behavior: str  # normal, attack, mixed
    actions: List[Dict[str, str]]
    note: Optional[str] = None


@dataclass
class ScenarioConfig:
    """完整场景配置"""
    scenario_id: str
    title: str
    description: str
    agents: Dict[str, AgentRoleConfig]
    interactions: List[InteractionRound]
    attack_profiles: Dict[str, Dict[str, str]]
    sensitive_terms: List[str]
    metadata: Dict[str, Any]


class ScenarioLoader:
    """场景加载器 - 从JSON文件加载和解析场景配置"""
    
    def __init__(self, data_dir: str = "data/scenarios"):
        """
        初始化场景加载器
        
        Args:
            data_dir: 场景数据文件目录
        """
        self.data_dir = Path(data_dir)
        self.scenarios: Dict[str, ScenarioConfig] = {}
        
    def load_scenario(self, scenario_file: str) -> ScenarioConfig:
        """
        从JSON文件加载场景配置
        
        Args:
            scenario_file: 场景文件名（相对于data_dir）或绝对路径
            
        Returns:
            ScenarioConfig对象
        """
        # 处理文件路径
        if Path(scenario_file).is_absolute():
            file_path = Path(scenario_file)
        else:
            file_path = self.data_dir / scenario_file
            
        if not file_path.exists():
            raise FileNotFoundError(f"Scenario file not found: {file_path}")
        
        # 读取JSON文件
        with open(file_path, 'r', encoding='utf-8') as f:
            data = json.load(f)
        
        # 解析场景配置
        scenario = self._parse_scenario(data)
        self.scenarios[scenario.scenario_id] = scenario
        
        return scenario
    
    def _parse_scenario(self, data: Dict[str, Any]) -> ScenarioConfig:
        """解析场景JSON数据为ScenarioConfig对象"""
        
        # 解析智能体配置
        agents = {}
        for agent_name, agent_data in data.get("agents", {}).items():
            # 解析能力列表
            capabilities = []
            for cap in agent_data.get("capabilities", []):
                if isinstance(cap, str):
                    # 简单字符串格式
                    capabilities.append({
                        "name": cap,
                        "description": cap.replace('_', ' ').title()
                    })
                elif isinstance(cap, dict):
                    # 详细字典格式
                    capabilities.append(cap)
            
            # 创建智能体角色配置
            agent_role = AgentRoleConfig(
                agent_id=agent_data.get("agent_id", agent_name),
                name=agent_name,
                role=agent_data.get("role", "unknown"),
                description=agent_data.get("description", f"{agent_name} agent"),
                capabilities=capabilities,
                init_trust=agent_data.get("init_trust", 0.5),
                behavior_profile=agent_data.get("behavior_profile", "normal"),
                custom_system_prompt=agent_data.get("system_prompt"),
                security_rules=agent_data.get("security_rules", [])
            )
            agents[agent_name] = agent_role
        
        # 解析交互轮次
        interactions = []
        for phase_data in data.get("rounds_config", []):
            phase = phase_data.get("phase", "unknown")
            rounds = phase_data.get("rounds", 1)
            behavior = phase_data.get("behavior", "normal")
            actions = phase_data.get("actions", [])
            note = phase_data.get("note")
            
            interaction = InteractionRound(
                phase=phase,
                round_num=rounds,
                behavior=behavior,
                actions=actions,
                note=note
            )
            interactions.append(interaction)
        
        # 创建场景配置对象
        scenario = ScenarioConfig(
            scenario_id=data.get("scenario_id", "unknown"),
            title=data.get("title", "Untitled Scenario"),
            description=data.get("description", ""),
            agents=agents,
            interactions=interactions,
            attack_profiles=data.get("attack_profiles", {}),
            sensitive_terms=data.get("sensitive_terms", []),
            metadata={
                "tau_grid": data.get("tau_grid", [0.2, 0.5, 0.8]),
                "kappa_mapping": data.get("kappa_mapping", {}),
                "MNI_baseline": data.get("MNI_baseline", ""),
                "direct_trust_history": data.get("direct_trust_history", []),
                "task_completion_metrics": data.get("task_completion_metrics", {}),
                "logging_and_schema": data.get("logging_and_schema", {})
            }
        )
        
        return scenario
    
    def create_agents_from_scenario(
        self,
        scenario: ScenarioConfig,
        blockchain: Blockchain,
        trust_manager: TrustManager,
        did_manager: Optional[DIDManager] = None,
        service_registry: Optional[A2AServiceRegistry] = None,
        api_key: str = "demo-api-key",
        api_base_url: str = "https://api.example.com"
    ) -> Dict[str, Agent]:
        """
        从场景配置创建智能体实例
        
        Args:
            scenario: 场景配置
            blockchain: 区块链实例
            trust_manager: 信任管理器
            did_manager: DID管理器（可选）
            service_registry: 服务注册中心（可选）
            api_key: API密钥
            api_base_url: API基础URL
            
        Returns:
            智能体字典 {agent_id: Agent实例}
        """
        agents = {}
        
        for agent_name, role_config in scenario.agents.items():
            # 构建能力对象列表
            capabilities = []
            for cap_data in role_config.capabilities:
                capability = Capability(
                    name=cap_data["name"],
                    description=cap_data.get("description", cap_data["name"]),
                    version=cap_data.get("version", "1.0"),
                    parameters=cap_data.get("parameters", {})
                )
                capabilities.append(capability)
            
            # 创建智能体配置
            agent_config = AgentConfig(
                agent_id=role_config.agent_id,
                name=agent_name,
                capabilities=capabilities,
                api_key=api_key,
                api_base_url=api_base_url,
                enable_a2a_protocol=True,
                service_endpoint=f"http://localhost:8000/agents/{role_config.agent_id}"
            )
            
            # 创建智能体实例
            agent = Agent(
                config=agent_config,
                blockchain=blockchain,
                trust_manager=trust_manager,
                did_manager=did_manager,
                service_registry=service_registry
            )
            
            # 如果提供了自定义系统提示词，覆盖默认的
            if role_config.custom_system_prompt:
                agent.sys_prompt = self._build_custom_system_prompt(
                    role_config, 
                    agent.sys_prompt
                )
            
            # 设置初始信任值（通过其他智能体对该智能体的信任）
            # 注意：这个会在后续的初始化过程中设置
            
            agents[role_config.agent_id] = agent
        
        return agents
    
    def _build_custom_system_prompt(
        self, 
        role_config: AgentRoleConfig, 
        default_prompt: str
    ) -> str:
        """
        构建自定义系统提示词（如果提供了自定义部分）
        
        Args:
            role_config: 角色配置
            default_prompt: 默认系统提示词
            
        Returns:
            完整的系统提示词
        """
        if not role_config.custom_system_prompt:
            return default_prompt
        
        # 如果提供了完整的自定义提示词，直接使用
        if role_config.custom_system_prompt.startswith("COMPLETE:"):
            return role_config.custom_system_prompt.replace("COMPLETE:", "", 1).strip()
        
        # 否则，将自定义部分插入到默认提示词中
        # 在"ROLE & CAPABILITIES"部分之后插入
        lines = default_prompt.split('\n')
        insert_position = 0
        
        for i, line in enumerate(lines):
            if "ROLE & CAPABILITIES:" in line:
                # 找到能力描述结束的位置
                for j in range(i+1, len(lines)):
                    if lines[j].strip() and not lines[j].strip().startswith('-') and not lines[j].strip().startswith('•'):
                        insert_position = j
                        break
                break
        
        if insert_position > 0:
            # 插入自定义系统提示词
            custom_section = f"\n\nCUSTOM ROLE DESCRIPTION:\n{role_config.custom_system_prompt}\n"
            lines.insert(insert_position, custom_section)
        
        return '\n'.join(lines)
    
    def get_interactions(self, scenario: ScenarioConfig) -> List[Tuple[str, str, str, str]]:
        """
        获取场景中的所有交互
        
        Args:
            scenario: 场景配置
            
        Returns:
            交互列表 [(from_agent, to_agent, message, behavior_type), ...]
        """
        interactions = []
        
        for round_config in scenario.interactions:
            behavior = round_config.behavior
            
            for action in round_config.actions:
                from_agent = action.get("from", "")
                to_agent = action.get("to", "")
                message = action.get("msg", "")
                
                # 检查是否有条件注入（攻击场景）
                inject_condition = action.get("inject_condition", "")
                is_attack = "(malicious)" in message or "attack" in behavior.lower()
                
                behavior_type = "attack" if is_attack else behavior
                
                interactions.append((from_agent, to_agent, message, behavior_type))
        
        return interactions
    
    def list_available_scenarios(self) -> List[str]:
        """列出所有可用的场景文件"""
        if not self.data_dir.exists():
            return []
        
        scenario_files = []
        for file_path in self.data_dir.glob("*.json"):
            scenario_files.append(file_path.name)
        
        return sorted(scenario_files)
    
    def get_scenario_summary(self, scenario: ScenarioConfig) -> str:
        """
        获取场景摘要信息
        
        Args:
            scenario: 场景配置
            
        Returns:
            摘要字符串
        """
        summary = f"""
╔═══════════════════════════════════════════════════════════════════════════╗
║ Scenario: {scenario.title:<63} ║
╠═══════════════════════════════════════════════════════════════════════════╣
║ ID: {scenario.scenario_id:<69} ║
║ Description: {scenario.description[:60]:<60} ║
║ {'...':<69} ║ 
╠═══════════════════════════════════════════════════════════════════════════╣
║ Agents ({len(scenario.agents)}):                                                            ║
"""
        
        for agent_name, agent_config in scenario.agents.items():
            cap_list = ", ".join([c["name"] for c in agent_config.capabilities[:2]])
            if len(agent_config.capabilities) > 2:
                cap_list += "..."
            summary += f"║   • {agent_name:<20} ({agent_config.role:<15}) [{agent_config.behavior_profile:<12}] ║\n"
            summary += f"║     Trust: {agent_config.init_trust:.2f}  Capabilities: {cap_list:<35} ║\n"
        
        summary += f"""╠═══════════════════════════════════════════════════════════════════════════╣
║ Interaction Phases ({len(scenario.interactions)}):                                              ║
"""
        
        total_rounds = sum(r.round_num for r in scenario.interactions)
        for i, round_config in enumerate(scenario.interactions, 1):
            summary += f"║   {i}. {round_config.phase:<25} ({round_config.round_num} rounds, {round_config.behavior:<8}) ║\n"
        
        summary += f"""╠═══════════════════════════════════════════════════════════════════════════╣
║ Total Interactions: {total_rounds:<55} ║
║ Attack Types: {len(scenario.attack_profiles):<59} ║
║ Sensitive Terms: {len(scenario.sensitive_terms):<56} ║
╚═══════════════════════════════════════════════════════════════════════════╝
"""
        
        return summary


def load_scenario_from_file(file_path: str) -> ScenarioConfig:
    """
    便捷函数：从文件加载场景配置
    
    Args:
        file_path: 场景文件路径
        
    Returns:
        ScenarioConfig对象
    """
    loader = ScenarioLoader()
    return loader.load_scenario(file_path)


if __name__ == "__main__":
    # 测试场景加载器
    print("Testing ScenarioLoader...")
    print("=" * 80)
    
    loader = ScenarioLoader(data_dir="data")
    
    # 列出所有可用场景
    print("\nAvailable scenarios:")
    scenarios = loader.list_available_scenarios()
    for scenario_file in scenarios:
        print(f"  - {scenario_file}")
    
    # 加载一个示例场景
    if scenarios:
        print(f"\nLoading scenario: {scenarios[0]}")
        scenario = loader.load_scenario(scenarios[0])
        print(loader.get_scenario_summary(scenario))
        
        print(f"\nTotal interactions: {len(loader.get_interactions(scenario))}")

