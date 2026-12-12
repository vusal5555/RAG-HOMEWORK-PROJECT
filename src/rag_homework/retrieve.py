from vector_store.vector import vector_store


def retrieve(query: str) -> list:
    response = vector_store.similarity_search(query, k=5)
    return response


if __name__ == "__main__":
    response = retrieve("How much does the Pro plan cost?")
    print(response)
