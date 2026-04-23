#!/usr/bin/env python3
"""
ONE-TIME SETUP — run this once, then add the printed IDs to your .env file.

    python setup.py

Creates:
  - Managed Agent (DocMind Summarizer)
  - Cloud Environment
"""
import os
import sys
import anthropic


def main() -> None:
    api_key = os.environ.get("ANTHROPIC_API_KEY")
    if not api_key:
        print("ERROR: ANTHROPIC_API_KEY not set", file=sys.stderr)
        sys.exit(1)

    client = anthropic.Anthropic(api_key=api_key)

    # --- Environment ---
    env_id = os.environ.get("ENVIRONMENT_ID")
    if env_id:
        print(f"Environment already configured: {env_id}")
    else:
        print("Creating environment...")
        env = client.beta.environments.create(
            name="docmind-agent-env",
            config={
                "type": "cloud",
                "networking": {"type": "unrestricted"},
            },
        )
        env_id = env.id
        print(f"  Created: {env_id}")

    # --- Agent ---
    agent_id = os.environ.get("AGENT_ID")
    if agent_id:
        print(f"Agent already configured: {agent_id}")
    else:
        print("Creating agent...")
        mcp_server_url = os.environ.get("MCP_SERVER_URL", "http://localhost:9000/sse")
        agent = client.beta.agents.create(
            name="DocMind-Agent Summarizer",
            model="claude-opus-4-7",
            system=(
                "You are a precise document summarization specialist. "
                "When given a document at /workspace/doc, produce a structured summary:\n"
                "1. Executive summary (≤ 150 words)\n"
                "2. Key points as a bulleted list (5–10 bullets)\n"
                "3. Notable data, figures, or dates (if present)\n"
                "4. Suggested follow-up questions (3 max)\n\n"
                "Be concise. Use plain language. Do not invent information not in the document."
            ),
            tools=[
                {
                    "type": "agent_toolset_20260401",
                    "default_config": {"enabled": True},
                    "configs": [
                        {"name": "bash", "enabled": False},
                        {"name": "web_fetch", "enabled": False},
                        {"name": "web_search", "enabled": False},
                    ],
                },
                {"type": "mcp_toolset", "mcp_server_name": "doctools"},
            ],
            mcp_servers=[
                {"type": "url", "name": "doctools", "url": mcp_server_url},
            ],
        )
        agent_id = agent.id
        print(f"  Created: {agent_id}  (version: {agent.version})")

    print("\nAdd these to your .env file:")
    print(f"  AGENT_ID={agent_id}")
    print(f"  ENVIRONMENT_ID={env_id}")


if __name__ == "__main__":
    main()
