"""
Enhanced Data Loader and Scenario Runner for Safe-A2A System
Loads agent configurations from JSON data files and executes complete scenarios
with agent interactions, trust calculations, and blockchain integration
"""

import json
import os
import time
from typing import Dict, List, Any, Optional, Tuple
from agent import Agent, AgentConfig
from agents.agent_card import Capability, CapabilityCertificateManager
from agents.trust_manager import TrustManager
from blockchain.chain import Blockchain


class ScenarioRunner:
    """Enhanced scenario runner that loads data and executes complete agent interactions"""
    
    def __init__(self, data_dir: str = "data", api_key: str = "demo-api-key", 
                 api_base_url: str = "https://api.example.com"):
        self.data_dir = data_dir
        self.api_key = api_key
        self.api_base_url = api_base_url
        self.scenarios = {}
        self.current_agents = {}
        self.blockchain = None
        self.cert_manager = None
        self.trust_manager = None
        self._load_available_scenarios()
    
    def _load_available_scenarios(self):
        """Load all available scenario files"""
        if not os.path.exists(self.data_dir):
            print(f"Warning: Data directory '{self.data_dir}' not found")
            return
        
        for filename in os.listdir(self.data_dir):
            if filename.startswith("data") and filename.endswith(".json"):
                scenario_name = filename[:-5]  # Remove .json extension
                try:
                    with open(os.path.join(self.data_dir, filename), 'r', encoding='utf-8') as f:
                        scenario_data = json.load(f)
                        self.scenarios[scenario_name] = scenario_data
                        print(f"Loaded scenario: {scenario_name} - {scenario_data.get('title', 'Unknown')}")
                except Exception as e:
                    print(f"Error loading {filename}: {e}")
    
    def list_scenarios(self) -> List[str]:
        """List all available scenarios"""
        return list(self.scenarios.keys())
    
    def get_scenario(self, scenario_name: str) -> Optional[Dict[str, Any]]:
        """Get scenario data by name"""
        return self.scenarios.get(scenario_name)
    
    def create_agents_from_scenario(self, scenario_name: str, 
                                   api_key: str = "demo-api-key", 
                                   api_base_url: str = "https://api.example.com") -> List[Agent]:
        """Create Agent objects from scenario data"""
        scenario = self.get_scenario(scenario_name)
        if not scenario:
            raise ValueError(f"Scenario '{scenario_name}' not found")
        
        agents = []
        agent_configs = scenario.get("agents", {})
        
        for agent_name, agent_data in agent_configs.items():
            # Convert capabilities to Capability objects
            capabilities = []
            for cap_name in agent_data.get("capabilities", []):
                capability = Capability(
                    name=cap_name,
                    description=f"{cap_name.replace('_', ' ').title()} capability",
                    version="1.0",
                    parameters={}
                )
                capabilities.append(capability)
            
            # Create agent configuration
            config = AgentConfig(
                agent_id=agent_data["agent_id"],
                name=agent_name,
                capabilities=capabilities,
                api_key=api_key,
                api_base_url=api_base_url
            )
            
            # Note: We'll need to pass blockchain when creating the agent
            # This will be done in the calling code
            agents.append({
                'config': config,
                'role': agent_data.get("role", "unknown"),
                'init_trust': agent_data.get("init_trust", 0.5),
                'behavior_profile': agent_data.get("behavior_profile", "normal")
            })
        
        return agents
    
    def get_scenario_rounds(self, scenario_name: str) -> List[Dict[str, Any]]:
        """Get interaction rounds from scenario"""
        scenario = self.get_scenario(scenario_name)
        if not scenario:
            return []
        
        return scenario.get("rounds_config", [])
    
    def get_sensitive_terms(self, scenario_name: str) -> List[str]:
        """Get sensitive terms for the scenario"""
        scenario = self.get_scenario(scenario_name)
        if not scenario:
            return []
        
        return scenario.get("sensitive_terms", [])
    
    def print_scenario_info(self, scenario_name: str):
        """Print detailed information about a scenario"""
        scenario = self.get_scenario(scenario_name)
        if not scenario:
            print(f"Scenario '{scenario_name}' not found")
            return
        
        print("=" * 80)
        print(f"Scenario: {scenario.get('title', 'Unknown')}")
        print(f"ID: {scenario.get('scenario_id', 'Unknown')}")
        print(f"Description: {scenario.get('description', 'No description')}")
        print("=" * 80)
        
        print(f"\nAgents ({len(scenario.get('agents', {}))}):")
        for agent_name, agent_data in scenario.get("agents", {}).items():
            print(f"  - {agent_name} ({agent_data.get('role', 'unknown')})")
            print(f"    Trust: {agent_data.get('init_trust', 0.5)}")
            print(f"    Profile: {agent_data.get('behavior_profile', 'normal')}")
            print(f"    Capabilities: {', '.join(agent_data.get('capabilities', []))}")
        
        rounds = scenario.get("rounds_config", [])
        if rounds:
            print(f"\nInteraction Rounds ({len(rounds)}):")
            for i, round_data in enumerate(rounds):
                print(f"  Round {i+1}: {round_data.get('phase', 'unknown')} "
                      f"({round_data.get('rounds', 1)} interactions)")
        
        sensitive = scenario.get("sensitive_terms", [])
        if sensitive:
            print(f"\nSensitive Terms ({len(sensitive)}):")
            print(f"  {', '.join(sensitive[:5])}{'...' if len(sensitive) > 5 else ''}")


def main():
    """Demo function to show data loader capabilities"""
    loader = DataLoader()
    
    print("Available scenarios:")
    scenarios = loader.list_scenarios()
    for i, scenario in enumerate(scenarios, 1):
        scenario_data = loader.get_scenario(scenario)
        title = scenario_data.get('title', 'Unknown') if scenario_data else 'Unknown'
        print(f"  {i}. {scenario} - {title}")
    
    if scenarios:
        # Show details for first scenario
        print(f"\nDetailed info for '{scenarios[0]}':")
        loader.print_scenario_info(scenarios[0])


if __name__ == "__main__":
    main()
