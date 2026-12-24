from pprint import pprint

from rag_homework.pipeline import main

while True:
    query = input("\nEnter your question: ")

    if query.lower() == "exit":
        break

    result = main(query, use_reranking=True)

    print("\n--- GENERATED RESPONSE ---")
    pprint(result["response"])

    print("\n--- RETRIEVED CONTEXTS ---")

    for doc in result["documents"]:
        print("\nSource:", doc.metadata["doc_id"])
        print(doc.page_content)
