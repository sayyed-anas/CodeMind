# Presenting CodeMind in an interview

## 30-second introduction

“I built a repository explorer that helps developers locate relevant code and verify how it works. It parses the source, embeds small code sections locally and combines semantic similarity with keyword matching. Each result opens the original file at the relevant lines. For generated explanations, users can opt into a Groq model that receives only the selected context and recent conversation.”

## Live demonstration

1. Start with a fresh chat. Ask **How does the checkout flow work?** Click a node. Show how checkout calls validation before payment and order storage. Explain that source order can differ from execution order.
2. Search **How are prices formatted?** The first match may discuss stored prices. Open the currency formatter in the next match and explain why multiple candidates matter.
3. Import your own small project ZIP. Use **Architecture** to show one local dependency. Export Markdown documentation.
4. Change one file, upload the revised ZIP with **Refresh index**, and check the count of reused files in Settings.
5. Run `python evaluate.py` and explain how you would investigate an incorrect first result. Give the test-set size and explain that these results describe only the bundled example.

## What happens internally?

The ZIP reader filters paths without extracting files to disk. Tree-sitter finds declaration boundaries. CodeMind keeps each chunk’s original path, symbol and one-based line range. It divides large blocks into smaller windows, embeds each chunk locally, and stores the vectors with the source snapshot. On a refresh it compares the source text at each path and embeds changed files only.

For search, the encoder creates a 384-dimensional query vector. Qdrant returns cosine scores. A BM25 score rewards matching terms while accounting for their frequency, and an extra identifier score favors matching symbols or file names. The base score combines 55% cosine, 32% normalized BM25, 13% identifier overlap and a small symbol bonus. Local search also adjusts for identifier variants, declaration type and test intent. Repeated hits from the same file get a ranking penalty to diversify results. The scoring weights are configurable in backend/search.py.

In Groq mode the backend sends the ranked snippets, recent conversation and question to the selected model. The answer is displayed next to source links. In local mode the app shows the retrieved evidence and can trace direct calls using parsed identifiers and imports.

## How to discuss the results

On the 12 example questions, the target file appeared first for 12 and within the first three chunks for 12 in the tuned local search. These same examples informed the ranking adjustments. This measures file retrieval only. It does not measure correctness of generated answers, general performance on unseen repositories, or whether every relevant file was retrieved.

To strengthen the project, create a separate question set for a repository you know well. Label expected files before running the benchmark. Compare keyword-only, vector-only and hybrid search. Record the latency of the first search separately from subsequent searches.

## Account isolation

After login, the server obtains the owner ID from a revocable session. Every repository lookup includes that ID. In-memory indexes use the owner, repository and revision together as a cache key. Chat requests can only use history from the current owner and repository. In a demo, use a private browser window to show that a second account cannot access your first account’s repository.

## Resume bullet to adapt after running and verifying it

Built CodeMind with React, FastAPI, Tree-sitter and Qdrant, combining MiniLM embeddings with BM25 search and clickable source citations. Retrieved the expected file in the top three results for 12 of 12 questions on a 13-file sample repository.
