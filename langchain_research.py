import os
from dotenv import load_dotenv
from langchain_groq import ChatGroq
from langchain_google_genai import ChatGoogleGenerativeAI
from langchain.agents import create_react_agent
from langchain.agents import AgentExecutor
from langchain import hub
from langchain.tools import tool
from duckduckgo_search import DDGS
import requests
from bs4 import BeautifulSoup

load_dotenv()

# ─── LLMs ────────────────────────────────────────────────────────────────────
groq_llm = ChatGroq(
    model="llama-3.3-70b-versatile",
    temperature=0,
    api_key=os.getenv("GROQ_API_KEY")
)

gemini_llm = ChatGoogleGenerativeAI(
    model="gemini-2.5-flash",
    temperature=0.3,
    google_api_key=os.environ["GEMINI_API_KEY"]
)

# ─── TOOLS ───────────────────────────────────────────────────────────────────
@tool
def web_search(query: str) -> str:
    """Search the web for a query. Returns top 5 results with title, URL, and snippet."""
    try:
        with DDGS() as ddgs:
            results = list(ddgs.text(query, max_results=5))
        if not results:
            return "No results found."
        output = []
        for i, r in enumerate(results, 1):
            output.append(f"{i}. {r['title']}\n   URL: {r['href']}\n   {r['body']}\n")
        return "\n".join(output)
    except Exception as e:
        return f"Search error: {str(e)}"

@tool
def read_webpage(url: str) -> str:
    """Read and extract the main text content from a webpage URL."""
    try:
        headers = {"User-Agent": "Mozilla/5.0"}
        response = requests.get(url, headers=headers, timeout=10)
        soup = BeautifulSoup(response.text, "html.parser")

        for tag in soup(["script", "style", "nav", "footer", "header"]):
            tag.decompose()

        text = soup.get_text(separator="\n", strip=True)
        return text[:4000] + "..." if len(text) > 4000 else text
    except Exception as e:
        return f"Could not read page: {str(e)}"

@tool
def write_research_report(research_notes: str) -> str:
    """
    Takes raw research notes and writes a structured, professional research report.
    Use this as the FINAL step after gathering enough information.
    """
    prompt = f"""
You are an expert research analyst. Based on the following research notes,
write a comprehensive, structured research report in Markdown format.

Structure your report exactly like this:

# [Topic] — Research Report

## Executive Summary
(2-3 sentence overview)

## Key Findings
(Bullet points of the most important facts)

## Detailed Analysis
(3-4 paragraphs of in-depth analysis)

## Sources & References
(List all URLs mentioned in the notes)

## Conclusion
(Final takeaway and recommendations)

---
RESEARCH NOTES:
{research_notes}

Write the complete report now:
"""
    response = gemini_llm.invoke(prompt)
    return response.content

# ─── AGENT SETUP (LangChain v1.x) ────────────────────────────────────────────
tools = [web_search, read_webpage, write_research_report]

# Pull the standard ReAct prompt from LangChain Hub
prompt = hub.pull("hwchase17/react")

agent = create_react_agent(
    llm=groq_llm,
    tools=tools,
    prompt=prompt
)

agent_executor = AgentExecutor(
    agent=agent,
    tools=tools,
    verbose=True,
    max_iterations=10,
    handle_parsing_errors=True
)

# ─── RUN ─────────────────────────────────────────────────────────────────────
def research(topic: str) -> str:
    print(f"\n🔍 Starting research on: {topic}\n{'='*60}\n")
    result = agent_executor.invoke({
        "input": f"""Research this topic thoroughly by following these steps:
1. Search the web for information about: {topic}
2. Read at least 2 relevant web pages for detailed information
3. Use the write_research_report tool to compile everything into a structured report

Topic: {topic}"""
    })
    print("\n" + "="*60)
    print("📄 FINAL RESEARCH REPORT")
    print("="*60)
    print(result["output"])
    return result["output"]

if __name__ == "__main__":
    topic = input("Enter research topic: ")
    research(topic)
