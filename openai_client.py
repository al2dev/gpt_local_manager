import os
from openai import OpenAI
from param import api_key


client = OpenAI(api_key=api_key) if api_key else None

def get_completion(messages_history, model="gpt-4o-mini"):
    if not client:
        return "Error: OPENAI_API_KEY not found in environment variables."

    try:
        response = client.chat.completions.create(
            model=model,
            messages=messages_history
        )
        return response.choices[0].message.content
    except Exception as e:
        return f"Error calling OpenAI API: {str(e)}" 