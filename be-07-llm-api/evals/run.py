import json
import sys
import urllib.error
import urllib.request
from pathlib import Path

URL = "http://localhost:8000/triage"


def ask(text: str) -> dict:
    request = urllib.request.Request(
        URL,
        data=json.dumps({"text": text}).encode(),
        headers={"Content-Type": "application/json"},
    )
    try:
        with urllib.request.urlopen(request, timeout=70) as response:
            return json.load(response)
    except urllib.error.HTTPError as exc:
        return json.load(exc)


def find_problems(case: dict, answer: dict) -> list[str]:
    if "error" in answer:
        return [answer["error"]]
    problems = []
    for field in ("category", "urgency"):
        if field in case and answer[field] != case[field]:
            problems.append(f"{field}: expected {case[field]}, got {answer[field]}")
    if answer["confidence"] >= case.get("max_confidence", 1.1):
        problems.append(f"confidence: expected below {case['max_confidence']}, got {answer['confidence']}")
    return problems


def main():
    path = Path(sys.argv[1]) if len(sys.argv) > 1 else Path(__file__).with_name("cases.json")
    cases = json.loads(path.read_text(encoding="utf-8"))
    category_matches = 0
    full_matches = 0
    for case in cases:
        answer = ask(case["text"])
        problems = find_problems(case, answer)
        category_matches += answer.get("category") == case["category"]
        full_matches += not problems
        print(f"{'FAIL' if problems else 'ok  '} {case['name']}")
        for problem in problems:
            print(f"       {problem}")
        print(f"       {json.dumps(answer, ensure_ascii=False)}")
    total = len(cases)
    print(f"\nCategory: {category_matches}/{total} ({100 * category_matches / total:.0f}%)")
    print(f"Everything checked: {full_matches}/{total}")


if __name__ == "__main__":
    try:
        main()
    except urllib.error.URLError as exc:
        sys.exit(f"Could not reach {URL}: {exc.reason}. Start the server first.")
