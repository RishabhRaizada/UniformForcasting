

import logging
from fastmcp import FastMCP
#Can Import Tools here like 
# from (foldername).(toolname) import function_name 




#Logging is Completely Optional but might help in identifying the reason
logging.basicConfig(level=logging.INFO)
logger = logging.getLogger("example-mcp") 


mcp = FastMCP("example_mcp_name") #Label - have to change this - thats what ai foundry will recognize the agent from


# ------------------------------------------
# (OPTIONAL) DATA LOADING PLACEHOLDERS
# ------------------------------------------
# Replace with DB calls, APIs, caches, etc.

# DATA_SOURCE_1 = ...
# DATA_SOURCE_2 = ...


# ------------------------------------------
# HELPER FUNCTIONS (OPTIONAL)
# ------------------------------------------
# These should NEVER return MCP responses directly
# They should ONLY return Python objects

def helper_function_example(param: str):
    """
    Replace with:
    - DB lookup
    - API call
    - Computation
    """
    return None


# ------------------------------------------
# MCP TOOL (SINGLE ENTRY POINT)
# ------------------------------------------
@mcp.tool()
def example_tool(input_1: str, input_2: str):
    """
    MCP TOOL RULES:
    - Always deterministic
    - Always returns FINAL response
    - Never calls another MCP tool
    """

    logger.info("Tool called")
    logger.info(f"INPUT_1={input_1}, INPUT_2={input_2}")


    if not input_1 or not input_2:
        return {
            "content": [{
                "type": "json",
                "json": {
                    "final": True,
                    "status": "error",
                    "reason": "REQUIRED_FIELDS_MISSING"
                }
            }]
        }

    # --------------------------------------
    # BUSINESS LOGIC PLACEHOLDER
    # --------------------------------------

    # - Any domain-specific logic

    result = None   # <-- REPLACE


    return {
        "content": [{
            "type": "json",
            "json": {
                "final": True,
                "status": "success",
                "data": result
            }
        }]
    }



if __name__ == "__main__":
    mcp.run(
        transport="streamable-http", #Transport layer supported 
        host="127.0.0.1",
        port=8000,
        path="/mcp", #Can add parameters here like the url can be localhost:8000/mcp/what-are-the-active-employees-in-banglore
        stateless_http=True
    )
