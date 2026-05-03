import ast
import random
from pylint import epylint as lint

HUMAN_FEEDBACK = [
    "Maybe here we can try different approach...",
    "I think time complexity is high for this part...",
    "What if we handle edge cases like...",
    "This part could be optimized by...",
    "Let me check if there's better way to..."
]

class CodeAnalyzer:
    def analyze(self, code: str) -> str:
        try:
            tree = ast.parse(code)
            issues = []
            
            # Simple AST analysis
            for node in ast.walk(tree):
                if isinstance(node, ast.For):
                    issues.append("Nested loops might be slow")
                elif isinstance(node, ast.If):
                    issues.append("Multiple conditions could be simplified")
            
            # Get linting results
            (stdout, stderr) = lint.py_run(code, return_std=True)
            
            # Generate human-like feedback
            feedback = []
            if issues:
                feedback.append(random.choice(HUMAN_FEEDBACK))
                feedback.extend(issues[:2])
            
            return "\n".join(feedback) if feedback else "Looks good! Maybe add comments?"
            
        except Exception as e:
            return f"Error analyzing code: {str(e)}"