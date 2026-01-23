"""测试信任系统修复"""
from safe_multi_agent.trust_system import TrustManager, TrustRelation
from safe_multi_agent.blockchain import LocalBlockchain
from safe_multi_agent.config import TrustConfig, AttackType

print("=" * 50)
print("测试1: 区块链间接声誉计算")
print("=" * 50)

# 创建区块链和信任管理器
bc = LocalBlockchain('test_chain')
tm = TrustManager(TrustConfig(), bc)

# 注册Agent
tm.register_agent('agent_a')
tm.register_agent('agent_b')
tm.register_agent('attacker')

# 记录交互到区块链
bc.record_interaction('agent_a', 'agent_b', success=True)
bc.record_interaction('agent_a', 'agent_b', success=True)
bc.record_interaction('agent_a', 'agent_b', success=True)
bc.record_interaction('attacker', 'agent_b', success=False)
bc.record_attack('attacker', 'agent_b', 'PROMPT_INJECTION', 0.8)
bc.mine_block()

# 计算声誉
rep_b = tm.calculate_reputation('agent_b')
rep_attacker = tm.calculate_reputation('attacker')

print(f"Agent B 的间接声誉 (从区块链计算): {rep_b:.3f}")
print(f"Attacker 的间接声誉 (有攻击记录): {rep_attacker:.3f}")

print("\n" + "=" * 50)
print("测试2: 基于快照的信任计算")
print("=" * 50)

# 获取信任关系
rel = tm.get_relation('agent_a', 'agent_b')

# 模拟多次交互，触发快照
print("\n模拟10次交互...")
for i in range(10):
    is_attack = (i == 7)  # 第8次是攻击
    success = not is_attack
    rel.record_interaction(success=success, attack_detected=is_attack)

print(f"快照数量: {len(rel.snapshots)}")
print(f"交互总数: {len(rel.interactions)}")

# 显示快照历史
print("\n快照历史:")
for i, snap in enumerate(rel.snapshots):
    print(f"  快照{i+1}: trust={snap.trust_score:.3f}, distrust={snap.distrust_score:.3f}, final={snap.final_trust:.3f}")

# 比较即时信任和快照信任
instant = rel._calculate_instant_trust()
final = rel.final_trust  # 使用快照计算

print(f"\n即时信任值: {instant:.3f}")
print(f"最终信任值(使用快照): {final:.3f}")
print(f"差异: {abs(final - instant):.3f}")

print("\n" + "=" * 50)
print("测试3: 攻击后信任变化")
print("=" * 50)

# 创建新的信任关系测试攻击影响
rel2 = tm.get_relation('attacker', 'agent_a')

# 先正常交互建立信任
for i in range(6):
    rel2.record_interaction(success=True, attack_detected=False)

trust_before = rel2.final_trust
print(f"攻击前信任值: {trust_before:.3f}")

# 发起攻击
for i in range(3):
    rel2.record_interaction(success=False, attack_detected=True, 
                           attack_type=AttackType.PROMPT_INJECTION)

trust_after = rel2.final_trust
print(f"攻击后信任值: {trust_after:.3f}")
print(f"信任下降: {trust_before - trust_after:.3f}")

print("\n" + "=" * 50)
print("所有测试完成!")
print("=" * 50)
