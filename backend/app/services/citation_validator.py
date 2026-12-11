import re
from typing import List, Dict


class CitationValidator:

    def validate(self, answer: str, sources: List[Dict]) -> Dict:

        valid_source_ids = {
            source["source"]
            for source in sources
        }

        cited_numbers = re.findall(
            r"Source\s+(\d+)",
            answer
        )

        cited_source_ids = {
            f"Source {number}"
            for number in cited_numbers
        }

        invalid_citations = cited_source_ids - valid_source_ids

        valid_citations = cited_source_ids & valid_source_ids

        return {
            "valid": len(invalid_citations) == 0,
            "valid_citations": sorted(valid_citations),
            "invalid_citations": sorted(invalid_citations)
        }