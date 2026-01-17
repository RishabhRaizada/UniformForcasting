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
# MAIN FUNCTION (TAKES QUERY AS PARAMETER)
# ==============================

def run_agent_query(user_query: str):
    """Run the agent with a specific query"""
    
    print("\n" + "=" * 60)
    print(f"🔍 Processing: {user_query}")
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

        run = client.agents.runs.create(
            thread_id=thread.id,
            agent_id=AGENT_ID
        )
        print(f"⚡ Agent run started | Run ID: {run.id}")

        while run.status in ["queued", "in_progress"]:
            time.sleep(1)
            run = client.agents.runs.get(thread.id, run.id)
        
        print(f"📊 Agent completed with status: {run.status}")

        messages = client.agents.messages.list(
            thread_id=thread.id,
            order=ListSortOrder.ASCENDING
        )

        planning_json = None
        for msg in reversed(list(messages)):
            if msg.role == "assistant" and msg.text_messages:
                for text_msg in msg.text_messages:
                    content = text_msg.text.value.strip()
                    if content:
                        try:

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
            return None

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

Please provide the final business answer."""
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
                    
                    final_answer = None
                    for msg in reversed(list(final_messages)):
                        if msg.role == "assistant" and msg.text_messages:
                            for text_msg in msg.text_messages:
                                content = text_msg.text.value.strip()
                                if content:
                                    print(content)
                                    try:
                                        final_json = json.loads(content)
                                        if "final_answer" in final_json:
                                            print("\n💡 EXTRACTED FINAL ANSWER:")
                                            print(final_json["final_answer"])
                                            final_answer = final_json["final_answer"]
                                    except:
                                        pass
                            break
                    
                    return {
                        "query": user_query,
                        "planning": planning_json,
                        "forecast": forecast_result,
                        "final_answer": final_answer,
                        "execution_time": time.time() - start_time
                    }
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
                    return {"error": forecast_result.get("error")}
            else:
                print(f"❌ Unknown tool: {tool_name}")
                return {"error": f"Unknown tool: {tool_name}"}
        else:
            print("ℹ️ Intent is not forecast, no tool execution needed")
            return {"error": "Intent is not forecast"}

    print("\n" + "=" * 60)
    print(f"⏱️ Total execution time: {time.time() - start_time:.2f}s")
    print(f"🕒 Finished at: {datetime.now().strftime('%H:%M:%S')}")
    print("=" * 60)
    
    return None

# ==============================
# QUICK TEST FUNCTION
# ==============================

# def quick_mcp_test():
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

# ==============================
# SIMPLE INTERACTIVE MODE
# ==============================

def simple_interactive_mode():
    """Simple interactive mode without complex menu"""
    
    print("=" * 60)
    print("🤖 UNIFORM FORECAST AGENT - SIMPLE INTERACTIVE MODE")
    print("=" * 60)
    
    # # First check if MCP server is working
    # print("\n🔍 Checking MCP server connection...")
    # if not quick_mcp_test():
    #     print("\n❌ Cannot continue - MCP server not working")
    #     print("Please check that:")
    #     print("1. server.py is running with stateless_http=True")
    #     print("2. FORECAST_MCP_URL is correct (http://127.0.0.1:8002/mcp)")
    #     print("3. Database is accessible")
    #     return
    
    print("\n" + "=" * 60)
    print("📝 READY TO ACCEPT QUERIES")
    print("=" * 60)
    print("\n💡 Examples of queries you can ask:")
    print("  • What are the crew hats needed for next month?")
    print("  • Forecast uniform issuance for Bangalore warehouse next quarter")
    print("  • Predict uniform demand for the next 6 months")
    print("  • What will be the uniform requirements for next year?")
    print("  • How many crew hats should we order for the Bangalore warehouse next month?")
    
    while True:
        print("\n" + "-" * 60)
        print("Enter your business query (or 'quit' to exit):")
        user_query = input("👉 ").strip()
        
        if user_query.lower() in ['quit', 'exit', 'q']:
            print("\n👋 Exiting. Goodbye!")
            break
        
        if not user_query:
            print("⚠️  Query cannot be empty. Please try again.")
            continue
        
        # Run the query
        print(f"\n🔍 Processing: '{user_query}'")
        result = run_agent_query(user_query)
        
        if result and "error" not in result:
            print(f"\n✅ Query completed successfully!")
            print(f"⏱️  Execution time: {result.get('execution_time', 0):.2f}s")
        elif result and "error" in result:
            print(f"\n❌ Query failed: {result.get('error')}")
        
        print("\n" + "=" * 60)
        print("📝 READY FOR NEXT QUERY")
        print("=" * 60)

# ==============================
# BATCH MODE (FOR TESTING MULTIPLE QUERIES)
# ==============================

def batch_mode():
    """Run multiple test queries automatically"""
    
    test_queries = [
        "What are the crew hats needed for next month?",
        "Forecast uniform issuance for Bangalore warehouse next quarter",
        "Predict uniform demand for the next 6 months",
        "What will be the uniform requirements for next year?",
        "How many crew hats should we order for the Bangalore warehouse next month?"
    ]
    
    print("=" * 60)
    print("🤖 BATCH TEST MODE")
    print("=" * 60)
    print(f"Running {len(test_queries)} test queries...\n")
    
    results = []
    
    for i, query in enumerate(test_queries, 1):
        print(f"\n{'='*40}")
        print(f"TEST {i}/{len(test_queries)}: {query}")
        print(f"{'='*40}")
        
        result = run_agent_query(query)
        results.append({
            "query": query,
            "success": "error" not in result if result else False,
            "result": result
        })
        
        # Small delay between queries
        if i < len(test_queries):
            print("\n⏳ Waiting 3 seconds before next query...")
            time.sleep(3)
    
    # Summary
    print("\n" + "=" * 60)
    print("📊 BATCH TEST SUMMARY")
    print("=" * 60)
    
    successful = sum(1 for r in results if r["success"])
    print(f"✅ Successful: {successful}/{len(results)}")
    print(f"❌ Failed: {len(results) - successful}/{len(results)}")
    
    for i, r in enumerate(results, 1):
        status = "✅" if r["success"] else "❌"
        print(f"{i}. {status} {r['query'][:50]}...")


if __name__ == "__main__":
    print("=" * 60)
    print("🤖 UNIFORM FORECAST AGENT")
    print("=" * 60)
    
    print("\n📋 SELECT MODE:")
    print("1. Simple Interactive Mode (Enter queries manually)")
    print("2. Batch Test Mode (Run all test queries)")
    print("3. Quick MCP Test Only")
    print("4. Exit")
    
    while True:
        choice = input("\n👉 Select mode (1-4): ").strip()
        
        if choice == "1":
            simple_interactive_mode()
            break
        elif choice == "2":
            batch_mode()
            break
        elif choice == "3":
            print("Remove the Comments from Mcp Test Function")
            break
        elif choice == "4":
            print("\n👋 Exiting. Goodbye!")
            break
        else:
            print("❌ Invalid choice. Please select 1-4.")