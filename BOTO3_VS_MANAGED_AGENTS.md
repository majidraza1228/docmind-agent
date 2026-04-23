# boto3 (Bedrock) vs Anthropic Managed Agents

Using boto3 means calling Claude via AWS Bedrock with the raw Converse/InvokeModel API. This document explains what you lose compared to Managed Agents for a use case like DocMind-Agent.

---

## 1. You Have to Write the Agentic Loop Yourself

With Managed Agents, Anthropic runs the tool-calling loop on their infrastructure:

```
receive prompt → decide to call tool → call tool → get result → decide next step → repeat → emit output
```

With boto3 + Bedrock raw API, you write that loop yourself:

```python
while True:
    response = bedrock.converse(model=..., messages=history, tools=tools)
    if response["stopReason"] == "tool_use":
        # extract tool call from response
        # call the tool yourself
        # append result to history
        # loop again
    elif response["stopReason"] == "end_turn":
        break
```

Every tool call requires a round trip through your code. A bug in the loop breaks the agent.

---

## 2. No Files API — File Handling Is Your Problem

Anthropic's Files API lets you upload once and mount the file directly into the agent's workspace at `/workspace/doc`. With boto3:

- No file mounting concept exists
- You either paste the entire document content into the prompt (expensive, token-heavy), or store it in S3 and write code to retrieve and inject it into every message
- You manage cleanup yourself — there is no `finally: delete_file()` pattern built in

---

## 3. No Session State or Workspace Isolation

Each Managed Agent session has its own isolated workspace. With boto3 + Bedrock:

- No session concept — completely stateless
- You maintain conversation history manually as a list of messages
- Two concurrent requests? You manage thread safety and state separation yourself
- No built-in file mounting at paths the model can reference

---

## 4. MCP Is Not Natively Supported

Bedrock has no built-in MCP integration. To use tools like `get_document_metadata`, `chunk_document`, and `detect_language`:

- You define them as Bedrock tool specs (JSON schema) manually
- You call them yourself when Bedrock returns `stopReason: tool_use`
- FastMCP's auto-generated schemas from Python type annotations are not usable — Bedrock does not speak MCP

---

## 5. Infrastructure Overhead

| Concern | boto3 / Bedrock | Managed Agents |
|---|---|---|
| Auth | AWS IAM roles, access keys, region config | One `ANTHROPIC_API_KEY` |
| Model access | Request Bedrock access per model, per region | Available immediately |
| Latency | Extra hop through AWS infrastructure | Direct to Anthropic |
| Latest models | Bedrock lags Anthropic releases by weeks/months | Same-day access |
| Opus 4.7 | Not on Bedrock yet | Available now |

---

## 6. Adaptive Thinking Not Available

This solution uses `thinking: {type: "adaptive"}` on Opus 4.7. Bedrock does not expose the same thinking configuration — you lose the extended reasoning capability that improves summary quality on complex documents.

---

## When boto3 / Bedrock Makes Sense

Bedrock is the right choice when:

- Your org requires AWS-only infrastructure (compliance, data residency)
- You need cross-model flexibility (Claude + Titan + Llama in one stack)
- You already have AWS IAM, VPC, and billing consolidated
- You need PrivateLink or VPC endpoints for air-gapped environments

---

## Summary

| Capability | boto3 / Bedrock | Managed Agents |
|---|---|---|
| Agentic tool loop | Write it yourself | Anthropic runs it |
| File mounting | Manual (paste or S3) | Built-in via Files API |
| Session isolation | Manual state management | Built-in per session |
| MCP support | Not supported | Native |
| Adaptive thinking | Not available | Configured on agent |
| Latest models | Delayed availability | Same-day |
| Setup complexity | AWS IAM + region + approval | One API key |

For autonomous document summarization with file mounting, tool calls, and streaming — Managed Agents eliminate roughly 150 lines of loop/state/tool-dispatch code you would otherwise write and maintain. The tradeoff is Anthropic-only, beta API lock-in.
