"""Citations: is what the model quotes really in the cited lines of a norm document?

quotes     find a quote in the lines of a norm document (locate, find), repairing wrong line numbers and whitespace/Markdown
           differences; compare the numbers of two texts (numbers, missing_numbers, widen)
rego       the citations in a Rego policy, checked per rule (rules, check, citation_map)
numbered   documents with line numbers as text for a prompt (numbered_documents)
"""

from . import numbered, quotes, rego

__all__ = ['numbered', 'quotes', 'rego']
