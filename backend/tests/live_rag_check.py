import asyncio

from app.rag.generation.rag_service import rag_service


async def main():

    print("\n========== GENERATION ==========\n")

    question = "What is the annual fee for the JEE course?"

    response = await rag_service.generate(question)

    print("Question:", question)
    print("Answer:", response.answer)

    print("\nCited sources:")

    for source in response.sources:
        print(source)

    print("\nInvalid references:", response.invalid_references)

    print("\n========== STREAMING ==========\n")

    question = "What scholarships and demo classes are available?"

    print("Question:", question)
    print("Answer:", end=" ", flush=True)

    async for event in rag_service.stream(question):

        if event["type"] == "token":
            print(event["data"], end="", flush=True)

        elif event["type"] == "sources":
            print("\n\nCited sources:")

            for source in event["data"]:
                print(source)

        elif event["type"] == "done":
            print(
                "\nInvalid references:",
                event["data"]["invalid_references"],
            )

            print("\nStreaming completed.")


if __name__ == "__main__":
    asyncio.run(main())