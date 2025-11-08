# agent.py

# import asyncio
# import yaml
# from core.loop import AgentLoop
# from core.session import MultiMCP

# def log(stage: str, msg: str):
#     """Simple timestamped console logger."""
#     import datetime
#     now = datetime.datetime.now().strftime("%H:%M:%S")
#     print(f"[{now}] [{stage}] {msg}")


# async def main():
#     print("🧠 Cortex-R Agent Ready")
#     user_input = input("🧑 What do you want to solve today? → ")

#     # Load MCP server configs from profiles.yaml
#     with open("config/profiles.yaml", "r") as f:
#         profile = yaml.safe_load(f)
#         mcp_servers = profile.get("mcp_servers", [])

#     multi_mcp = MultiMCP(server_configs=mcp_servers)
#     print("Agent before initialize")
#     await multi_mcp.initialize()

#     agent = AgentLoop(
#         user_input=user_input,
#         dispatcher=multi_mcp  # now uses dynamic MultiMCP
#     )

#     try:
#         final_response = await agent.run()
#         print("\n💡 Final Answer:\n", final_response.replace("FINAL_ANSWER:", "").strip())

#     except Exception as e:
#         log("fatal", f"Agent failed: {e}")
#         raise


# if __name__ == "__main__":
#     asyncio.run(main())


# agent.py (refactored to expose run_agent)
import asyncio
import yaml
from core.loop import AgentLoop
from core.session import MultiMCP

def log(stage: str, msg: str):
    import datetime
    now = datetime.datetime.now().strftime("%H:%M:%S")
    print(f"[{now}] [{stage}] {msg}")

async def _run_with_profile(user_input: str, profile_path: str = "config/profiles.yaml") -> str:
    """Internal: initialize MCPs and run the agent loop. Returns final_response string."""
    # Load MCP server configs from profiles.yaml
    with open(profile_path, "r") as f:
        profile = yaml.safe_load(f)
        mcp_servers = profile.get("mcp_servers", [])

    multi_mcp = MultiMCP(server_configs=mcp_servers)
    log("agent", "Agent before initialize")
    await multi_mcp.initialize()

    agent = AgentLoop(
        user_input=user_input,
        dispatcher=multi_mcp
    )

    try:
        final_response = await agent.run()
        # Agent responses seem to prefix "FINAL_ANSWER:" — normalize
        if isinstance(final_response, str):
            out = final_response.replace("FINAL_ANSWER:", "").strip()
        else:
            out = str(final_response)
        log("agent", "Agent finished")
        return out
    except Exception as e:
        log("fatal", f"Agent failed: {e}")
        raise

# Public async API for other modules (Telegram)
async def run_agent(user_input: str, profile_path: str = "config/profiles.yaml") -> str:
    """
    Run the agent for the provided user_input string and return the final response.
    This is non-interactive, suitable for being called from other processes (e.g., Telegram).
    """
    return await _run_with_profile(user_input, profile_path)

# Preserve interactive CLI behavior
if __name__ == "__main__":
    import sys
    async def _main_cli():
        print("🧠 Cortex-R Agent Ready (interactive)")
        # If CLI args provided, use them; else prompt
        if len(sys.argv) > 1:
            user_input = " ".join(sys.argv[1:])
        else:
            user_input = input("🧑 What do you want to solve today? → ")
        res = await run_agent(user_input)
        print("\n💡 Final Answer:\n", res)

    asyncio.run(_main_cli())



# Find the ASCII values of characters in INDIA and then return sum of exponentials of those values.
# How much Anmol singh paid for his DLF apartment via Capbridge? 
# What do you know about Don Tapscott and Anthony Williams?
# What is the relationship between Gensol and Go-Auto?
# which course are we teaching on Canvas LMS?
# Summarize this page: https://theschoolof.ai/ and send it to ytscientist.krishna@gmail.com
# What is the log value of the amount that Anmol singh paid for his DLF apartment via Capbridge? 


# Insert current f1 standings in a google sheets file and send the link to ytscientist.krishna@gmail.com
# fetch info on l&t company from web and send a brief to me on ytscientist.krishna@gmail.com

# Find the Current Point Standings of F1 Racers, then put that into a Google Excel Sheet, and then share the link to this sheet on ytscientist.krishna@gmail.com


## COULD GO IN MODELS.JSON
# "gemma3:12b": {
#       "type": "ollama",
#       "model": "gemma3:12b",
#       "embedding_model": "gemma3:12b",
#       "url": {
#         "generate": "http://localhost:11434/api/generate",
#         "embed": "http://localhost:11434/api/embeddings"
#       }
#     },