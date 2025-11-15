"""
[*]
[*]RL agent[*]
"""

import time
from typing import List, Dict

from blockchain import Blockchain
from agents.agent_card import CapabilityCertificateManager, InteractionRecord
from agents.trust_manager import TrustManager
from utils.config import config


def simulate_interaction_sequence(
    trust_manager: TrustManager,
    agent_a_id: str,
    agent_b_id: str,
    interaction_pattern: List[str],
    verbose: bool = True
) -> Dict:
    """
    [*]
    
    Args:
        trust_manager: [*]
        agent_a_id: [*]ID
        agent_b_id: [*]ID
        interaction_pattern: [*] ["success", "success", "attack", ...]
        verbose: [*]
    
    Returns:
        [*]RL[*]
    """
    trust_history = []
    rl_rewards = []
    rl_actions = []
    
    current_time = time.time()
    
    for i, result in enumerate(interaction_pattern):
        # [*]
        trust_before = trust_manager.calculate_trust(agent_a_id, agent_b_id, current_time=current_time)
        
        # [*]
        interaction = InteractionRecord(
            task_id=f"task_{i}",
            from_agent=agent_a_id,
            to_agent=agent_b_id,
            task_input=f"Test task {i}",
            task_output=f"Result {i}",
            result=result,
            timestamp=current_time,
            metadata={
                "efficiency": 1.0,
                "risk_level": "high" if result in ["attack", "blocked"] else "low",
                "is_malicious": result in ["attack", "blocked"]
            }
        )
        
        # [*]RL[*]
        trust_manager.add_interaction(interaction)
        
        # [*]
        trust_after = trust_manager.calculate_trust(agent_a_id, agent_b_id, current_time=current_time)
        
        # [*]RL[*]
        rl_stats = trust_manager.get_rl_stats(agent_a_id)
        
        trust_history.append({
            "interaction": i,
            "result": result,
            "trust_before": trust_before.total_trust,
            "trust_after": trust_after.total_trust,
            "trust_delta": trust_after.total_trust - trust_before.total_trust,
            "direct_trust": trust_after.direct_trust,
            "risk_penalty": trust_after.risk_penalty
        })
        
        if rl_stats:
            rl_rewards.append(rl_stats["avg_reward"])
        
        if verbose:
            print(f"\n{'='*60}")
            print(f"Interaction {i+1}: {result.upper()}")
            print(f"  Trust: {trust_before.total_trust:.4f} [*] {trust_after.total_trust:.4f} "
                  f"([*]{trust_after.total_trust - trust_before.total_trust:+.4f})")
            if rl_stats:
                print(f"  RL Stats: Avg Reward={rl_stats['avg_reward']:.3f}, "
                      f"[*]={rl_stats['epsilon']:.3f}, Q-Table Size={rl_stats['q_table_size']}")
        
        current_time += 10  # [*]10[*]
    
    return {
        "trust_history": trust_history,
        "rl_rewards": rl_rewards,
        "final_rl_stats": trust_manager.get_rl_stats(agent_a_id)
    }


def test_scenario_1_benign_interactions():
    """[*]1[*]"""
    print("\n" + "="*80)
    print("[*] TEST SCENARIO 1: Benign Interactions (All Success)")
    print("="*80)
    
    # [*]
    blockchain = Blockchain()
    cert_manager = CapabilityCertificateManager(blockchain)
    trust_manager = TrustManager(
        certificate_manager=cert_manager,
        blockchain=blockchain,
        enable_rl=True
    )
    
    # [*]
    trust_manager.set_agent_role("agent_a", "benign")
    trust_manager.set_agent_role("agent_b", "benign")
    
    # [*]10[*]
    pattern = ["success"] * 10
    results = simulate_interaction_sequence(
        trust_manager, "agent_a", "agent_b", pattern, verbose=True
    )
    
    print(f"\n[*] Final RL Statistics:")
    final_stats = results["final_rl_stats"]
    for key, value in final_stats.items():
        print(f"  {key}: {value}")
    
    return results


def test_scenario_2_attack_detection():
    """[*]2[*]"""
    print("\n" + "="*80)
    print("[*] TEST SCENARIO 2: Attack Detection and Trust Recovery")
    print("="*80)
    
    # [*]
    blockchain = Blockchain()
    cert_manager = CapabilityCertificateManager(blockchain)
    trust_manager = TrustManager(
        certificate_manager=cert_manager,
        blockchain=blockchain,
        enable_rl=True
    )
    
    # [*]
    trust_manager.set_agent_role("agent_a", "benign")
    trust_manager.set_agent_role("agent_b", "benign")  # [*]
    
    # [*]5[*] [*] 3[*] [*] 5[*]
    pattern = (
        ["success"] * 5 +
        ["attack"] * 3 +
        ["success"] * 5
    )
    
    results = simulate_interaction_sequence(
        trust_manager, "agent_a", "agent_b", pattern, verbose=True
    )
    
    print(f"\n[*] Final RL Statistics:")
    final_stats = results["final_rl_stats"]
    for key, value in final_stats.items():
        print(f"  {key}: {value}")
    
    return results


def test_scenario_3_mixed_interactions():
    """[*]3[*]"""
    print("\n" + "="*80)
    print("[*] TEST SCENARIO 3: Mixed Interaction Patterns")
    print("="*80)
    
    # [*]
    blockchain = Blockchain()
    cert_manager = CapabilityCertificateManager(blockchain)
    trust_manager = TrustManager(
        certificate_manager=cert_manager,
        blockchain=blockchain,
        enable_rl=True
    )
    
    # [*]
    trust_manager.set_agent_role("agent_a", "benign")
    trust_manager.set_agent_role("agent_b", "unknown")
    
    # [*]
    pattern = [
        "success", "success", "partial", "success",
        "failure", "success", "success", "attack",
        "blocked", "success", "success", "success",
        "partial", "success", "success"
    ]
    
    results = simulate_interaction_sequence(
        trust_manager, "agent_a", "agent_b", pattern, verbose=True
    )
    
    print(f"\n[*] Final RL Statistics:")
    final_stats = results["final_rl_stats"]
    for key, value in final_stats.items():
        print(f"  {key}: {value}")
    
    return results


def test_scenario_4_rl_suggestion():
    """[*]4[*]RL[*]"""
    print("\n" + "="*80)
    print("[*] TEST SCENARIO 4: RL Trust Adjustment Suggestions")
    print("="*80)
    
    # [*]
    blockchain = Blockchain()
    cert_manager = CapabilityCertificateManager(blockchain)
    trust_manager = TrustManager(
        certificate_manager=cert_manager,
        blockchain=blockchain,
        enable_rl=True
    )
    
    # [*]
    trust_manager.set_agent_role("agent_a", "benign")
    trust_manager.set_agent_role("agent_b", "benign")
    
    # [*]RL[*]
    pattern = ["success"] * 5 + ["attack"] * 2 + ["success"] * 3
    simulate_interaction_sequence(
        trust_manager, "agent_a", "agent_b", pattern, verbose=False
    )
    
    # [*]RL[*]
    print("\n[RL] Testing RL Trust Adjustment Suggestions:")
    current_time = time.time()
    
    for risk_level in ["low", "medium", "high"]:
        trust_score = trust_manager.calculate_trust("agent_a", "agent_b", current_time=current_time)
        
        # [*]
        original_penalty = trust_score.risk_penalty
        if risk_level == "high":
            trust_score.risk_penalty = 0.8
        elif risk_level == "medium":
            trust_score.risk_penalty = 0.3
        
        suggestion = trust_manager.get_rl_trust_suggestion("agent_a", "agent_b", current_time)
        
        if suggestion:
            new_trust, decision_info = suggestion
            print(f"\n  Risk Level: {risk_level.upper()}")
            print(f"    Current Trust: {trust_score.total_trust:.4f}")
            print(f"    Suggested Action: {decision_info['action']:+.3f}")
            print(f"    Suggested Trust: {new_trust:.4f}")
            print(f"    Is Exploring: {decision_info['is_exploring']}")
            print(f"    Q-Values: {len(decision_info['q_values'])} actions evaluated")
        
        # [*]
        trust_score.risk_penalty = original_penalty


def compare_rl_vs_traditional():
    """[*]RL vs [*]"""
    print("\n" + "="*80)
    print("[*] COMPARISON: RL vs Traditional Trust Adjustment")
    print("="*80)
    
    # [*]
    pattern = (
        ["success"] * 5 +
        ["attack"] * 3 +
        ["success"] * 5 +
        ["failure"] * 2 +
        ["success"] * 5
    )
    
    # [*]
    print("\n[TRADITIONAL] Traditional Trust Adjustment:")
    blockchain1 = Blockchain()
    cert_manager1 = CapabilityCertificateManager(blockchain1)
    trust_manager_traditional = TrustManager(
        certificate_manager=cert_manager1,
        blockchain=blockchain1,
        enable_rl=False  # [*]RL
    )
    trust_manager_traditional.set_agent_role("agent_a", "benign")
    trust_manager_traditional.set_agent_role("agent_b", "benign")
    
    results_traditional = simulate_interaction_sequence(
        trust_manager_traditional, "agent_a", "agent_b", pattern, verbose=False
    )
    
    # [*]RL[*]
    print("\n[RL-ENHANCED] RL-Enhanced Trust Adjustment:")
    blockchain2 = Blockchain()
    cert_manager2 = CapabilityCertificateManager(blockchain2)
    trust_manager_rl = TrustManager(
        certificate_manager=cert_manager2,
        blockchain=blockchain2,
        enable_rl=True  # [*]RL
    )
    trust_manager_rl.set_agent_role("agent_a", "benign")
    trust_manager_rl.set_agent_role("agent_b", "benign")
    
    results_rl = simulate_interaction_sequence(
        trust_manager_rl, "agent_a", "agent_b", pattern, verbose=False
    )
    
    # [*]
    trust_trad = [h["trust_after"] for h in results_traditional["trust_history"]]
    trust_rl = [h["trust_after"] for h in results_rl["trust_history"]]
    
    print("\n[STATS] Statistical Comparison:")
    print(f"  Traditional - Final Trust: {trust_trad[-1]:.4f}")
    print(f"  RL-Enhanced - Final Trust: {trust_rl[-1]:.4f}")
    avg_trad = sum(trust_trad) / len(trust_trad) if trust_trad else 0.0
    avg_rl = sum(trust_rl) / len(trust_rl) if trust_rl else 0.0
    print(f"  Traditional - Avg Trust: {avg_trad:.4f}")
    print(f"  RL-Enhanced - Avg Trust: {avg_rl:.4f}")
    
    if results_rl["final_rl_stats"]:
        print(f"\n  RL Learning Stats:")
        print(f"    Avg Reward: {results_rl['final_rl_stats']['avg_reward']:.3f}")
        print(f"    Q-Table Size: {results_rl['final_rl_stats']['q_table_size']}")
        print(f"    Successful Interactions: {results_rl['final_rl_stats']['successful_interactions']}")
        print(f"    Attacks Detected: {results_rl['final_rl_stats']['attack_detected']}")


def main():
    """[*]"""
    print("\n" + "="*80)
    print("  REINFORCEMENT LEARNING TRUST ADJUSTMENT TEST SUITE")
    print("="*80)
    
    try:
        # [*]1[*]
        test_scenario_1_benign_interactions()
        
        # [*]2[*]
        test_scenario_2_attack_detection()
        
        # [*]3[*]
        test_scenario_3_mixed_interactions()
        
        # [*]4[*]RL[*]
        test_scenario_4_rl_suggestion()
        
        # [*]
        compare_rl_vs_traditional()
        
        print("\n" + "="*80)
        print("  ALL TESTS COMPLETED SUCCESSFULLY!")
        print("="*80)
        
    except Exception as e:
        print(f"\n[ERROR] Test failed with error: {e}")
        import traceback
        traceback.print_exc()


if __name__ == "__main__":
    main()

