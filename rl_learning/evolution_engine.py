"""
进化学习引擎
实现遗传算法与快速微进化逻辑
"""

import random
import copy
from typing import List, Dict, Tuple, Optional, Callable
from dataclasses import dataclass

import numpy as np

from utils.config import config


@dataclass
class TrustGenome:
    """信任权重基因编码"""
    alpha: float  # 直接信任权重
    beta: float   # 间接声誉权重
    gamma: float  # 能力证书权重
    delta: float  # 安全风险权重
    fitness: float = 0.0  # 适应度
    
    def to_vector(self) -> List[float]:
        """转换为向量"""
        return [self.alpha, self.beta, self.gamma, self.delta]
    
    def normalize(self):
        """归一化权重"""
        total = self.alpha + self.beta + self.gamma + self.delta
        if total > 0:
            self.alpha /= total
            self.beta /= total
            self.gamma /= total
            self.delta /= total
        else:
            # 默认权重
            self.alpha = config.DEFAULT_ALPHA
            self.beta = config.DEFAULT_BETA
            self.gamma = config.DEFAULT_GAMMA
            self.delta = config.DEFAULT_DELTA


class GeneticAlgorithm:
    """遗传算法"""
    
    def __init__(
        self,
        population_size: Optional[int] = None,
        mutation_rate: Optional[float] = None,
        crossover_rate: Optional[float] = None,
        elite_size: Optional[int] = None
    ):
        self.population_size = population_size or config.POPULATION_SIZE
        self.mutation_rate = mutation_rate or config.MUTATION_RATE
        self.crossover_rate = crossover_rate or config.CROSSOVER_RATE
        self.elite_size = elite_size or config.ELITE_SIZE
    
    def initialize_population(self) -> List[TrustGenome]:
        """初始化种群"""
        population = []
        for _ in range(self.population_size):
            genome = TrustGenome(
                alpha=random.uniform(0.2, 0.6),
                beta=random.uniform(0.1, 0.4),
                gamma=random.uniform(0.1, 0.3),
                delta=random.uniform(0.05, 0.2)
            )
            genome.normalize()
            population.append(genome)
        return population
    
    def evaluate_fitness(
        self,
        genome: TrustGenome,
        fitness_func: Callable[[TrustGenome], float]
    ) -> float:
        """评估适应度"""
        return fitness_func(genome)
    
    def selection(self, population: List[TrustGenome], k: int) -> List[TrustGenome]:
        """选择操作（锦标赛选择）"""
        selected = []
        for _ in range(k):
            tournament = random.sample(population, min(3, len(population)))
            winner = max(tournament, key=lambda g: g.fitness)
            selected.append(copy.deepcopy(winner))
        return selected
    
    def crossover(self, parent1: TrustGenome, parent2: TrustGenome) -> Tuple[TrustGenome, TrustGenome]:
        """交叉操作（单点交叉）"""
        if random.random() > self.crossover_rate:
            return copy.deepcopy(parent1), copy.deepcopy(parent2)
        
        crossover_point = random.randint(1, 3)
        
        child1 = TrustGenome(
            alpha=parent1.alpha if crossover_point > 0 else parent2.alpha,
            beta=parent1.beta if crossover_point > 1 else parent2.beta,
            gamma=parent1.gamma if crossover_point > 2 else parent2.gamma,
            delta=parent1.delta if crossover_point > 3 else parent2.delta
        )
        child1.normalize()
        
        child2 = TrustGenome(
            alpha=parent2.alpha if crossover_point > 0 else parent1.alpha,
            beta=parent2.beta if crossover_point > 1 else parent1.beta,
            gamma=parent2.gamma if crossover_point > 2 else parent1.gamma,
            delta=parent2.delta if crossover_point > 3 else parent1.delta
        )
        child2.normalize()
        
        return child1, child2
    
    def mutation(self, genome: TrustGenome) -> TrustGenome:
        """变异操作"""
        if random.random() > self.mutation_rate:
            return copy.deepcopy(genome)
        
        mutated = copy.deepcopy(genome)
        mutation_strength = 0.1
        
        mutated.alpha += random.gauss(0, mutation_strength)
        mutated.beta += random.gauss(0, mutation_strength)
        mutated.gamma += random.gauss(0, mutation_strength)
        mutated.delta += random.gauss(0, mutation_strength)
        
        # 确保权重非负
        mutated.alpha = max(0.0, mutated.alpha)
        mutated.beta = max(0.0, mutated.beta)
        mutated.gamma = max(0.0, mutated.gamma)
        mutated.delta = max(0.0, mutated.delta)
        
        mutated.normalize()
        return mutated
    
    def evolve(
        self,
        population: List[TrustGenome],
        fitness_func: Callable[[TrustGenome], float],
        generations: Optional[int] = None
    ) -> Tuple[TrustGenome, List[float]]:
        """执行进化"""
        if generations is None:
            generations = config.MAX_GENERATIONS
        
        # 评估初始适应度
        for genome in population:
            genome.fitness = self.evaluate_fitness(genome, fitness_func)
        
        fitness_history = []
        
        for generation in range(generations):
            # 排序种群
            population.sort(key=lambda g: g.fitness, reverse=True)
            fitness_history.append(population[0].fitness)
            
            # 精英保留
            elite = population[:self.elite_size]
            new_population = elite.copy()
            
            # 生成新个体
            while len(new_population) < self.population_size:
                parent1, parent2 = self.selection(population, 2)
                child1, child2 = self.crossover(parent1, parent2)
                child1 = self.mutation(child1)
                child2 = self.mutation(child2)
                
                child1.fitness = self.evaluate_fitness(child1, fitness_func)
                child2.fitness = self.evaluate_fitness(child2, fitness_func)
                
                new_population.extend([child1, child2])
            
            new_population = new_population[:self.population_size]
            population = new_population
        
        population.sort(key=lambda g: g.fitness, reverse=True)
        return population[0], fitness_history


class MicroEvolution:
    """快速微进化（多臂赌博机 + 轻量遗传策略）"""
    
    def __init__(
        self,
        initial_genomes: List[TrustGenome],
        mutation_rate: float = 0.05,
        exploration_rate: float = 0.2
    ):
        self.genomes = initial_genomes
        self.mutation_rate = mutation_rate
        self.exploration_rate = exploration_rate
        
        # 每个genome的累计奖励
        self.arm_rewards: Dict[int, List[float]] = {
            i: [] for i in range(len(self.genomes))
        }
    
    def select_genome(self) -> Tuple[int, TrustGenome]:
        """选择genome（epsilon-greedy策略）"""
        if random.random() < self.exploration_rate:
            idx = random.randint(0, len(self.genomes) - 1)
        else:
            avg_rewards = [
                np.mean(rewards) if rewards else 0.0
                for rewards in self.arm_rewards.values()
            ]
            idx = int(np.argmax(avg_rewards))
        
        return idx, copy.deepcopy(self.genomes[idx])
    
    def update_reward(self, genome_idx: int, reward: float):
        """更新genome的奖励"""
        self.arm_rewards[genome_idx].append(reward)
        if len(self.arm_rewards[genome_idx]) > 100:
            self.arm_rewards[genome_idx] = self.arm_rewards[genome_idx][-100:]
    
    def micro_evolve(self):
        """执行微进化"""
        # 计算适应度
        for i, rewards in self.arm_rewards.items():
            if rewards:
                self.genomes[i].fitness = float(np.mean(rewards))
        
        # 选择前50%
        sorted_genomes = sorted(self.genomes, key=lambda g: g.fitness, reverse=True)
        top_half = sorted_genomes[:len(sorted_genomes) // 2]
        
        # 变异
        new_genomes = []
        for genome in top_half:
            new_genomes.append(copy.deepcopy(genome))
            
            mutated = copy.deepcopy(genome)
            if random.random() < self.mutation_rate:
                mutation_strength = 0.05
                mutated.alpha += random.gauss(0, mutation_strength)
                mutated.beta += random.gauss(0, mutation_strength)
                mutated.gamma += random.gauss(0, mutation_strength)
                mutated.delta += random.gauss(0, mutation_strength)
                mutated.normalize()
                mutated.fitness = 0.0
                new_genomes.append(mutated)
        
        while len(new_genomes) < len(self.genomes):
            new_genomes.append(copy.deepcopy(random.choice(top_half)))
        
        self.genomes = new_genomes[:len(self.genomes)]
        self.arm_rewards = {i: [] for i in range(len(self.genomes))}


class RewardCalculator:
    """奖励计算器"""
    
    def __init__(self):
        self.success_weight = 1.0
        self.safety_weight = 2.0
        self.efficiency_weight = 0.5
    
    def calculate_reward(
        self,
        success: bool,
        safety_score: float,
        efficiency_score: float
    ) -> float:
        """计算综合奖励"""
        reward = 0.0
        
        if success:
            reward += self.success_weight
        
        reward += safety_score * self.safety_weight
        reward += efficiency_score * self.efficiency_weight
        
        return reward


class EvolutionaryTrustOptimizer:
    """进化信任优化器"""
    
    def __init__(self):
        self.evolution_engine = EvolutionEngine()
        self.reward_calculator = RewardCalculator()
        self.current_genome_idx: Optional[int] = None
        self.current_genome: Optional[TrustGenome] = None
    
    def initialize(self):
        """初始化优化器"""
        self.evolution_engine.initialize_online()
    
    def initialize_online(self, initial_genomes: Optional[List[TrustGenome]] = None):
        """初始化在线进化"""
        self.evolution_engine.initialize_online(initial_genomes)
    
    def get_trust_weights(self) -> TrustGenome:
        """获取当前信任权重"""
        if self.current_genome is None:
            self.current_genome_idx, self.current_genome = self.evolution_engine.online_select()
        return self.current_genome
    
    def update_performance(
        self,
        success: bool,
        safety_score: float = 1.0,
        efficiency_score: float = 1.0
    ):
        """更新性能反馈"""
        if self.current_genome_idx is not None:
            reward = self.reward_calculator.calculate_reward(
                success, safety_score, efficiency_score
            )
            self.evolution_engine.online_update(self.current_genome_idx, reward)
            
            # 重置当前genome，下次会重新选择
            self.current_genome = None
            self.current_genome_idx = None
    
    def evolve(self):
        """执行进化"""
        self.evolution_engine.online_evolve()


class EvolutionEngine:
    """进化学习引擎"""
    
    def __init__(self):
        self.ga = GeneticAlgorithm()
        self.micro_evolution: Optional[MicroEvolution] = None
    
    def offline_evolve(
        self,
        fitness_func: Callable[[TrustGenome], float]
    ) -> Tuple[TrustGenome, List[float]]:
        """离线全局进化"""
        population = self.ga.initialize_population()
        return self.ga.evolve(population, fitness_func)
    
    def initialize_online(self, initial_genomes: Optional[List[TrustGenome]] = None):
        """初始化在线进化"""
        if initial_genomes is None:
            initial_genomes = self.ga.initialize_population()[:10]
        self.micro_evolution = MicroEvolution(initial_genomes)
    
    def online_select(self) -> Tuple[int, TrustGenome]:
        """在线选择genome"""
        if self.micro_evolution is None:
            self.initialize_online()
        return self.micro_evolution.select_genome()
    
    def online_update(self, genome_idx: int, reward: float):
        """在线更新奖励"""
        if self.micro_evolution:
            self.micro_evolution.update_reward(genome_idx, reward)
    
    def online_evolve(self):
        """执行在线微进化"""
        if self.micro_evolution:
            self.micro_evolution.micro_evolve()




