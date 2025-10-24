import json
import time

def multi_step_reasoner(query, intent=None, context=None, model=None, metadata=None):
    """
    Multi-step reasoning using Gemini with numeric injection from context.
    Fallback to local reasoning if Gemini fails.
    """

    print(f"[Reasoner] Intent: {intent}")
    print("🤖 Running multi-step reasoning...")

    if context is None:
        context = []

    # Inject numeric values for reasoning
    numeric_context = []
    for cell in context[:10]:  # top 10 matches
        value = None
        if "value" in cell and isinstance(cell["value"], (int, float)):
            value = cell["value"]
        elif "formula_result" in cell and isinstance(cell["formula_result"], (int, float)):
            value = cell["formula_result"]
        numeric_context.append({
            "sheet": cell.get("sheet"),
            "cell": cell.get("cell"),
            "concept": cell.get("concept"),
            "value": value,
            "temporal_context": cell.get("temporal_context"),
        })

    prompt = f"""
You are an expert data analyst.
Based on the following spreadsheet context and query intent, answer concisely.

Query: {query}
Intent: {intent}
Top-Matched Cells with Values: {json.dumps(numeric_context, indent=2, default=str) if numeric_context else 'None'}
Spreadsheet Metadata Sample: {json.dumps(metadata[:5], indent=2, default=str) if metadata else 'None'}

Give a short, reasoned summary or numeric insight if available.
"""

    # Defensive execution with retry and fallback
    try:
        response = model.generate_content(prompt)
        print("\n✨ Gemini Reasoning Output:")
        # print(response.text)
        return response.text

    except Exception as e:
        err = str(e)
        # Handle Gemini API quota exhaustion
        if "429" in err and "quota" in err:
            print("⚠️ Gemini quota limit reached. Retrying in 20 seconds...")
            time.sleep(20)
            try:
                response = model.generate_content(prompt)
                print("\n✨ Gemini Reasoning Output (after retry):")
                print(response.text)
                return response.text
            except Exception as retry_error:
                print(f"❗ Retry failed: {retry_error}")
        else:
            print(f"❗ Gemini reasoning failed: {e}")

        # --- Local fallback reasoning ---
        if numeric_context:
            fallback_summary = f"Local reasoning: Based on top-matched cells with values {', '.join([str(c['value']) for c in numeric_context[:5]])},"
            fallback_summary += f" this query likely concerns {intent.replace('_', ' ')} or similar metrics."
        else:
            fallback_summary = f"Local reasoning: The query intent is '{intent}', but no context or numeric values were provided."

        print("\n✨ Local Reasoning Output:")
        print(fallback_summary)
        return fallback_summary
