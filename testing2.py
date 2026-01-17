import time
import requests
from datetime import datetime
import json
from azure.ai.projects import AIProjectClient
from azure.identity import DefaultAzureCredential
from azure.ai.agents.models import ListSortOrder, ToolOutput

# ==============================
# CONFIG
# ==============================

PROJECT_ENDPOINT = "https://testapiagent-resource.services.ai.azure.com/api/projects/testapiagent"
AGENT_ID = "asst_SpEmSC9vrQSKkkgnJ3RjyHJm"

# Local Forecast MCP - Update this to your local server or ngrok
FORECAST_MCP_URL = "http://127.0.0.1:8002/mcp"  # Local server
# OR if using ngrok: "https://YOUR-NGROK-URL.ngrok-free.dev/mcp"

# ==============================
# MCP TOOL EXECUTOR (CORRECT VERSION)
# ==============================

def execute_mcp_tool(tool_name: str, arguments: dict):
    """Execute MCP tool using correct protocol"""
    
    print(f"🔮 Executing {tool_name} via MCP")
    print(f"📝 Arguments: {arguments}")
    
    # Use MCP protocol: tools/call
    payload = {
        "jsonrpc": "2.0",
        "method": "tools/call",  # ← MCP protocol method
        "params": {
            "name": tool_name,  # ← Tool name (forecast_from_sql)
            "arguments": arguments  # ← Tool arguments
        },
        "id": 1
    }
    
    headers = {
        "Accept": "application/json, text/event-stream, */*",
        "Content-Type": "application/json"
        # NO session ID needed (stateless mode)
    }
    
    try:
        response = requests.post(
            FORECAST_MCP_URL,
            json=payload,
            headers=headers,
            timeout=30
        )
        
        print(f"📡 MCP Response Status: {response.status_code}")
        
        if response.status_code != 200:
            error_msg = f"MCP call failed: {response.status_code} {response.text[:200]}"
            print(f"❌ {error_msg}")
            return {"error": error_msg}
        
        # Parse the response
        lines = response.text.splitlines()
        for line in lines:
            if line.startswith("data:"):
                data_line = line.replace("data:", "", 1).strip()
                try:
                    mcp_payload = json.loads(data_line)
                    
                    if "result" in mcp_payload:
                        result = mcp_payload["result"]
                        
                        # Extract the forecast data
                        if "structuredContent" in result and "content" in result["structuredContent"]:
                            content = result["structuredContent"]["content"]
                            if content and len(content) > 0:
                                forecast_data = content[0].get("json", {})
                                print(f"✅ Forecast received successfully")
                                print(f"📊 Forecast data: {json.dumps(forecast_data, indent=2)}")
                                return forecast_data
                        elif "content" in result:
                            # Alternative format
                            for item in result["content"]:
                                if item.get("type") == "json":
                                    forecast_data = item.get("json", {})
                                    print(f"✅ Forecast received successfully")
                                    print(f"📊 Forecast data: {json.dumps(forecast_data, indent=2)}")
                                    return forecast_data
                    
                    # If we got here but have result, return it
                    if "result" in mcp_payload:
                        return mcp_payload["result"]
                    
                    return mcp_payload
                    
                except json.JSONDecodeError as e:
                    print(f"❌ Failed to parse JSON: {e}")
                    print(f"📦 Raw response: {response.text[:500]}")
                    return {"error": f"Failed to parse JSON: {str(e)}"}
        
        return {"error": "No valid response received"}
            
    except Exception as e:
        error_msg = f"MCP call exception: {str(e)}"
        print(f"❌ {error_msg}")
        return {"error": error_msg}

# ==============================
# MAIN (UPDATED)
# ==============================

def main():
    user_query = "What will be the forecasted uniform issuance for Bangalore warehouse next month?"

    print("=" * 60)
    print("🔧 FORECAST MCP AGENT DIAGNOSTIC - FINAL")
    print("=" * 60)
    print("User Query:", user_query)
    print("=" * 60)

    start_time = time.time()

    client = AIProjectClient(
        endpoint=PROJECT_ENDPOINT,
        credential=DefaultAzureCredential()
    )

    with client:
        # 1️⃣ Create thread
        thread = client.agents.threads.create()
        print("✅ Thread created")

        # 2️⃣ Send user query
        client.agents.messages.create(
            thread_id=thread.id,
            role="user",
            content=user_query
        )
        print("📨 User query sent")

        # 3️⃣ Start agent run
        run = client.agents.runs.create(
            thread_id=thread.id,
            agent_id=AGENT_ID
        )
        print(f"⚡ Agent run started | Run ID: {run.id}")

        # 4️⃣ Wait for agent to complete
        while run.status in ["queued", "in_progress"]:
            time.sleep(1)
            run = client.agents.runs.get(thread.id, run.id)
        
        print(f"📊 Agent completed with status: {run.status}")

        # 5️⃣ Get agent's response (planning JSON)
        messages = client.agents.messages.list(
            thread_id=thread.id,
            order=ListSortOrder.ASCENDING
        )

        # Find the latest assistant message
        planning_json = None
        for msg in reversed(list(messages)):
            if msg.role == "assistant" and msg.text_messages:
                for text_msg in msg.text_messages:
                    content = text_msg.text.value.strip()
                    if content:
                        try:
                            # Try to parse as JSON
                            data = json.loads(content)
                            if "forecast" in data and "tool" in data["forecast"]:
                                planning_json = data
                                print("✅ Found planning JSON from agent")
                                break
                        except:
                            pass
                if planning_json:
                    break

        if not planning_json:
            print("❌ No planning JSON found from agent")
            return

        print("\n" + "=" * 40)
        print("📋 AGENT PLANNING OUTPUT")
        print("=" * 40)
        print(json.dumps(planning_json, indent=2))

        # 6️⃣ Execute the MCP tool based on agent's planning
        if planning_json.get("intent") == "forecast":
            forecast_info = planning_json.get("forecast", {})
            tool_name = forecast_info.get("tool")
            arguments = forecast_info.get("arguments", {})
            
            if tool_name == "forecast_from_sql":
                print("\n" + "=" * 40)
                print("🚀 EXECUTING FORECAST TOOL")
                print("=" * 40)
                
                # FIX: Update arguments to use months_ahead instead of horizon_months
                if "horizon_months" in arguments:
                    arguments["months_ahead"] = arguments["horizon_months"]
                    del arguments["horizon_months"]
                    print("⚠️  Converted horizon_months → months_ahead")
                
                # Ensure warehouse is included
                if "warehouse" not in arguments:
                    arguments["warehouse"] = "BLR"
                
                print(f"📤 Tool arguments: {json.dumps(arguments, indent=2)}")
                
                # Execute MCP tool
                forecast_result = execute_mcp_tool(tool_name, arguments)
                
                print("\n" + "=" * 40)
                print("📊 FORECAST RESULT")
                print("=" * 40)
                print(json.dumps(forecast_result, indent=2))
                
                # Check if we got a valid forecast
                if "error" not in forecast_result:
                    # 7️⃣ Create a new agent run with the forecast result
                    print("\n" + "=" * 40)
                    print("🤖 SENDING FORECAST TO AGENT FOR FINAL ANSWER")
                    print("=" * 40)
                    
                    # Format the forecast result for the agent
                    forecast_summary = json.dumps(forecast_result, indent=2)
                    
                    client.agents.messages.create(
                        thread_id=thread.id,
                        role="user",
                        content=f"""Based on the forecast tool execution, here are the results:

{forecast_summary}

Please provide the final business answer for how many crew hats are needed next month."""
                    )
                    
                    # Start new run
                    run = client.agents.runs.create(
                        thread_id=thread.id,
                        agent_id=AGENT_ID
                    )
                    
                    # Wait for completion
                    while run.status in ["queued", "in_progress"]:
                        time.sleep(1)
                        run = client.agents.runs.get(thread.id, run.id)
                    
                    print(f"📊 Final agent run status: {run.status}")
                    
                    # Get final answer
                    final_messages = client.agents.messages.list(
                        thread_id=thread.id,
                        order=ListSortOrder.ASCENDING
                    )
                    
                    print("\n" + "=" * 60)
                    print("🎯 FINAL BUSINESS ANSWER")
                    print("=" * 60)
                    
                    # Find the latest assistant message (the final answer)
                    for msg in reversed(list(final_messages)):
                        if msg.role == "assistant" and msg.text_messages:
                            for text_msg in msg.text_messages:
                                content = text_msg.text.value.strip()
                                if content:
                                    print(content)
                                    # Try to parse as JSON
                                    try:
                                        final_json = json.loads(content)
                                        if "final_answer" in final_json:
                                            print("\n💡 EXTRACTED FINAL ANSWER:")
                                            print(final_json["final_answer"])
                                    except:
                                        pass
                            break
                else:
                    print(f"\n❌ Forecast tool failed: {forecast_result.get('error')}")
                    print("Sending error back to agent...")
                    
                    client.agents.messages.create(
                        thread_id=thread.id,
                        role="user",
                        content=f"The forecast tool failed with error: {forecast_result.get('error')}. Please provide an error response."
                    )
                    
                    # Start new run
                    run = client.agents.runs.create(
                        thread_id=thread.id,
                        agent_id=AGENT_ID
                    )
                    
                    while run.status in ["queued", "in_progress"]:
                        time.sleep(1)
                        run = client.agents.runs.get(thread.id, run.id)
                    
                    # Get error response
                    error_messages = client.agents.messages.list(
                        thread_id=thread.id,
                        order=ListSortOrder.ASCENDING
                    )
                    
                    for msg in reversed(list(error_messages)):
                        if msg.role == "assistant" and msg.text_messages:
                            for text_msg in msg.text_messages:
                                print(f"\n❌ Agent error response: {text_msg.text.value}")
                            break
            else:
                print(f"❌ Unknown tool: {tool_name}")
        else:
            print("ℹ️ Intent is not forecast, no tool execution needed")

    print("\n" + "=" * 60)
    print(f"⏱️ Total execution time: {time.time() - start_time:.2f}s")
    print(f"🕒 Finished at: {datetime.now().strftime('%H:%M:%S')}")
    print("=" * 60)

# ==============================
# QUICK TEST FUNCTION
# ==============================

def quick_mcp_test():
    """Quick test to verify MCP server is working"""
    print("\n" + "=" * 60)
    print("🔍 QUICK MCP SERVER TEST")
    print("=" * 60)
    
    test_sql = """
    SELECT '2024-01' as month, 100 as issued_qty UNION ALL
    SELECT '2024-02' as month, 120 as issued_qty UNION ALL
    SELECT '2024-03' as month, 110 as issued_qty UNION ALL
    SELECT '2024-04' as month, 130 as issued_qty UNION ALL
    SELECT '2024-05' as month, 140 as issued_qty UNION ALL
    SELECT '2024-06' as month, 125 as issued_qty
    """
    
    test_args = {
        "sql": test_sql,
        "item_name": "test crew hat",
        "months_ahead": 1,
        "warehouse": "BLR",
        "mode": "stable"
    }
    
    result = execute_mcp_tool("forecast_from_sql", test_args)
    
    if "error" not in result:
        print("✅ MCP server is working correctly!")
        return True
    else:
        print("❌ MCP server test failed")
        return False

if __name__ == "__main__":
    # First run a quick test
    if quick_mcp_test():
        # If MCP is working, run the full agent test
        print("\n" + "=" * 60)
        print("🚀 RUNNING FULL AGENT TEST")
        print("=" * 60)
        main()
    else:
        print("\n❌ Cannot run full test - MCP server not working")
        print("Check that:")
        print("1. server.py is running with stateless_http=True")
        print("2. FORECAST_MCP_URL is correct (http://127.0.0.1:8002/mcp)")
        print("3. Database is accessible")