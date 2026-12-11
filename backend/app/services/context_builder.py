from typing import List, Dict


class ContextBuilder:

    def build_context(self, documents: List[Dict]) -> str:

        if not documents:
            return ""

        context_parts = []

        for index, document in enumerate(documents, start=1):

            source = f"""
[Source {index}]
Document: {document["document_name"]}
Page: {document["page_number"]}

Content:
{document["text"]}
"""

            context_parts.append(source.strip())

        return "\n\n".join(context_parts)