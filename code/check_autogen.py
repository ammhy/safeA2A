"""检查AutoGen是否可用"""
try:
    from autogen_agentchat.agents import AssistantAgent
    from autogen_ext.models.openai import OpenAIChatCompletionClient
    print("AutoGen is available!")
except ImportError as e:
    print(f"AutoGen not available: {e}")
