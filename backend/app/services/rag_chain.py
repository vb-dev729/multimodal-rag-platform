from langchain_core.runnables import RunnableLambda


class RAGAnswerChain:

    def __init__(self, prompt_builder, llm_service):

        self.prompt_builder = prompt_builder
        self.llm_service = llm_service

        self.chain = (
            RunnableLambda(self.build_prompt)
            | RunnableLambda(self.generate_answer)
        )

    def build_prompt(self, inputs):

        return self.prompt_builder.build_prompt(
            query=inputs["query"],
            context=inputs["context"],
            history=inputs.get(
                "history",
                "No previous conversation."
            )
        )

    def generate_answer(self, prompt):

        return self.llm_service.generate_answer(prompt)

    def invoke(
        self,
        query: str,
        context: str,
        history: str = "No previous conversation."
    ):

        return self.chain.invoke({
            "query": query,
            "context": context,
            "history": history
        })