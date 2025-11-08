# modules/action.py

from typing import Dict, Any, Union
from pydantic import BaseModel
import ast

# Optional logging fallback
try:
    from agent import log
except ImportError:
    import datetime
    def log(stage: str, msg: str):
        now = datetime.datetime.now().strftime("%H:%M:%S")
        print(f"[{now}] [{stage}] {msg}")


class ToolCallResult(BaseModel):
    tool_name: str
    arguments: Dict[str, Any]
    result: Union[str, list, dict]
    raw_response: Any


# def parse_function_call(response: str) -> tuple[str, Dict[str, Any]]:
#     """
#     Parses a FUNCTION_CALL string like:
#     "FUNCTION_CALL: add|a=5|b=7"
#     Into a tool name and a dictionary of arguments.
#     """
#     try:
#         if not response.startswith("FUNCTION_CALL:"):
#             raise ValueError("Invalid function call format.")

#         _, raw = response.split(":", 1)
#         parts = [p.strip() for p in raw.split("|")]
#         tool_name, param_parts = parts[0], parts[1:]

#         args = {}
#         for part in param_parts:
#             if "=" not in part:
#                 raise ValueError(f"Invalid parameter: {part}")
#             key, val = part.split("=", 1)

#             # Try parsing as literal, fallback to string
#             try:
#                 parsed_val = ast.literal_eval(val)
#             except Exception:
#                 parsed_val = val.strip()

#             # Support nested keys (e.g., input.value)
#             keys = key.split(".")
#             current = args
#             for k in keys[:-1]:
#                 current = current.setdefault(k, {})
#             current[keys[-1]] = parsed_val

#         log("parser", f"Parsed: {tool_name} → {args}")
#         return tool_name, args

#     except Exception as e:
#         log("parser", f"❌ Parse failed: {e}")
#         raise

# Immediate fix (what to paste)

# Replace your parse_function_call in modules/action.py with the version below. It keeps the robust parsing I recommended earlier and disables # as a comment char so values that start with # (or contain it) are preserved.

# Replace your existing parse_function_call with this improved version.
# import shlex
# import ast
# import json
# import csv
# import io

# def _parse_value(val: str):
#     """Try multiple strategies to convert a string token into Python objects."""
#     val = val.strip()
#     if val == "":
#         return ""

#     # 1) Try ast.literal_eval
#     try:
#         return ast.literal_eval(val)
#     except Exception:
#         pass

#     # 2) Try JSON
#     try:
#         return json.loads(val)
#     except Exception:
#         pass

#     # 3) If looks like a bracketed list, split using CSV (handles quoted items)
#     if val.startswith("[") and val.endswith("]"):
#         inner = val[1:-1].strip()
#         if inner == "":
#             return []
#         try:
#             reader = csv.reader([inner], skipinitialspace=True)
#             parsed = next(reader)
#             parsed = [p.strip().strip('"').strip("'") for p in parsed]
#             return parsed
#         except Exception:
#             pass

#     # 4) Strip surrounding quotes if present
#     if (val.startswith('"') and val.endswith('"')) or (val.startswith("'") and val.endswith("'")):
#         return val[1:-1]
#     return val


# def parse_function_call(response: str) -> tuple[str, dict]:
#     """
#     Robust FUNCTION_CALL parser.

#     Example input:
#       "FUNCTION_CALL: extract_table_to_sheet|markdown=# Formula 1 Standings|title=Formula 1 Standings|recipient=me@example.com"

#     Returns (tool_name, args_dict)
#     """
#     try:
#         if not response or not response.startswith("FUNCTION_CALL:"):
#             raise ValueError("Invalid function call format.")

#         _, raw = response.split(":", 1)
#         raw = raw.strip()

#         # Use shlex to split on '|' while preserving quoted strings and disabling # as comment
#         lexer = shlex.shlex(raw, posix=True)
#         lexer.whitespace_split = True
#         lexer.whitespace = "|"
#         # IMPORTANT: do not treat '#' as comment start (so values starting with '#' survive)
#         lexer.commenters = ""
#         parts = list(lexer)

#         if len(parts) == 0:
#             raise ValueError("No function name found.")

#         tool_name = parts[0].strip()
#         args = {}

#         for part in parts[1:]:
#             if not part or part.strip() == "":
#                 continue
#             if "=" not in part:
#                 # skip stray tokens (or raise if you prefer)
#                 continue
#             key, val = part.split("=", 1)
#             key = key.strip()
#             parsed_val = _parse_value(val)
#             # support nested keys like a.b.c
#             keys = key.split(".")
#             current = args
#             for k in keys[:-1]:
#                 if k not in current or not isinstance(current[k], dict):
#                     current[k] = {}
#                 current = current[k]
#             current[keys[-1]] = parsed_val

#         try:
#             log("parser", f"Parsed: {tool_name} → {args}")
#         except Exception:
#             pass

#         return tool_name, args

#     except Exception as e:
#         try:
#             log("parser", f"❌ Parse failed: {e}")
#         except Exception:
#             pass
#         raise

# modules/action.py  (replace existing parse_function_call with this)
import ast
import json
from typing import Dict, Any, Tuple

def parse_function_call(response: str) -> Tuple[str, Dict[str, Any]]:
    """
    Parses FUNCTION_CALL strings.
    Supports two formats:
      1) New (recommended): "FUNCTION_CALL: tool_name|args=<JSON object>"
         Example:
            FUNCTION_CALL: create_sheet|args={"title":"F1 | 2025","values":[["Driver","Pts"],["Max","100"]]}
      2) Legacy: "FUNCTION_CALL: tool_name|param1=val1|param2=val2"
         Where valN may be Python literals parseable by ast.literal_eval.

    Returns (tool_name, args_dict).

    Raises ValueError on bad format.
    """
    try:
        if not response.startswith("FUNCTION_CALL:"):
            raise ValueError("Invalid function call format: missing 'FUNCTION_CALL:' prefix")

        _, raw = response.split(":", 1)
        parts = [p.strip() for p in raw.split("|")]
        tool_name = parts[0]
        param_parts = parts[1:]

        # If no params -> empty args
        if not param_parts:
            return tool_name, {}

        # Support the single 'args=<json>' canonical form
        if len(param_parts) == 1 and param_parts[0].startswith("args="):
            json_text = param_parts[0][len("args="):].strip()
            try:
                args = json.loads(json_text)
                if not isinstance(args, dict):
                    raise ValueError("args must be a JSON object (dictionary)")
                return tool_name, args
            except json.JSONDecodeError as je:
                raise ValueError(f"Failed to parse JSON args: {je}")

        # Otherwise, fallback to legacy parsing (key=value|key2=value2)
        args: Dict[str, Any] = {}
        for part in param_parts:
            if "=" not in part:
                raise ValueError(f"Invalid parameter (no '='): {part}")
            key, val = part.split("=", 1)
            key = key.strip()
            val = val.strip()

            # Try parsing val as a Python literal, otherwise treat as string without quotes
            parsed_val = None
            try:
                parsed_val = ast.literal_eval(val)
            except Exception:
                # fallback: strip possible surrounding quotes, keep as string
                if (val.startswith('"') and val.endswith('"')) or (val.startswith("'") and val.endswith("'")):
                    parsed_val = val[1:-1]
                else:
                    parsed_val = val

            # Support nested keys like a.b.c
            keys = key.split(".")
            cur = args
            for k in keys[:-1]:
                cur = cur.setdefault(k, {})
            cur[keys[-1]] = parsed_val

        return tool_name, args

    except Exception as e:
        # Keep original behavior of raising helpful error
        raise ValueError(f"parse_function_call failed: {e}") from e

