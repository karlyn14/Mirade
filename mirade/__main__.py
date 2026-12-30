"""python -m mirade : print the version and a copy-paste example."""
from . import __version__

EXAMPLE = '''from mirade import Guard

guard = Guard(provider="groq", model="openai/gpt-oss-20b")   # set GROQ_API_KEY first (free key at console.groq.com)
f1 = guard.trust("Refunds are allowed within 30 days.")
f2 = guard.trust_tool_result("get_order", "placed 40 days ago")
d = guard.check_change(task="Refund request.", options={"A": "approve", "B": "reject"},
                       previous="A", new="B", cited=[f1, f2])
print(d.needs_review, d.verdict, d.reason)'''


def main() -> None:
    print(f"mirade {__version__}\n")
    print("Check whether an agent's change of answer is backed by the facts it cited.")
    print("It fails closed: if the check cannot run, needs_review is True.\n")
    print(EXAMPLE)


if __name__ == "__main__":
    main()
