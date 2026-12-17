from html.parser import HTMLParser
import csv
import json
import sys
from pathlib import Path

def _ensure_project_import_path():
    project_root = str(Path(__file__).resolve().parent.parent)
    if project_root not in sys.path:
        sys.path.insert(0, project_root)

_ensure_project_import_path()
from utils.constants import (
    PROCESSED_EVAL_PATH,
    PROCESSED_DIR,
    PROCESSED_TRAIN_PATH,
    PROJECT_ROOT,
)

class myHTMLParser(HTMLParser):
    def __init__(self, text=""):
        self.ignore_tags = {"script", "style"}
        super().__init__(convert_charrefs=True)
        if text:
            self.parse(text)

    def reset(self):
        super().reset()  # Resets internal HTMLParser state
        self.text_fragments = []
        self.ignore_depth = 0

    def parse(self, text):
        self.reset()
        self.feed(text)
        self.close()
        return self.get_text()

    def handle_starttag(self, tag, attrs):
        if tag.lower() in self.ignore_tags:
            self.ignore_depth += 1

    def handle_endtag(self, tag):
        if tag.lower() in self.ignore_tags and self.ignore_depth > 0:
            self.ignore_depth -= 1

    def handle_data(self, data):
        if self.ignore_depth == 0:
            cleaned = data.strip()
            if cleaned:
                self.text_fragments.append(cleaned)

    def get_text(self):
        return " ".join(self.text_fragments)

def clean_title(text):
    parser = myHTMLParser()
    cleaned_text = parser.parse(text)
    # Remove trailing whitespaces and conver to lowercase
    text = cleaned_text.strip().lower()
    return text

def clean_body(query, text):
    parser = myHTMLParser()
    cleaned_text = parser.parse(text)
    # Remove trailing whitespaces and convert to lowercase
    text = cleaned_text.strip().lower().split()
    body_hits = {term: [] for term in query.split()}
    for pos, term in enumerate(text):
        if term in body_hits:
            body_hits[term].append(pos)
    return len(text), body_hits

def load_data(file_path):
    query_assignments = {}
    query_groups = {}
    input_path = Path(file_path)
    if not input_path.is_absolute():
        input_path = PROJECT_ROOT / input_path

    with input_path.open('r', encoding='utf-8') as file:
        reader = csv.DictReader(file)
        for row in reader:
            query = row["query"]
            if query not in query_assignments:
                if len(query_assignments) == 100:
                    break
                query_number = len(query_assignments)
                if query_number < 50:
                    query_assignments[query] = ("train", f"D{query_number + 1}")
                else:
                    query_assignments[query] = ("eval", f"E{query_number - 49}")
                query_groups[query] = []

    with input_path.open('r', encoding='utf-8') as file:
        reader = csv.DictReader(file)
        for row in reader:
            assignment = query_assignments.get(row["query"])
            if assignment is None:
                continue

            split, query_id = assignment
            title = clean_title(row["product_title"])
            len_body, body_hits = clean_body(row["query"], row["product_description"])
            processed_row = {
                "query_id": query_id,
                "doc_id": row["id"],
                "query": row["query"],
                "title": title,
                "body_length": len_body,
                "body_hits": body_hits,
                "relevance": int(row["median_relevance"])-1,
            }
            query_groups[row["query"]].append(processed_row)

    train_data = [
        query_groups[query]
        for query, (split, _) in query_assignments.items()
        if split == "train"
    ]
    eval_data = [
        query_groups[query]
        for query, (split, _) in query_assignments.items()
        if split == "eval"
    ]

    PROCESSED_DIR.mkdir(parents=True, exist_ok=True)
    with PROCESSED_TRAIN_PATH.open('w', encoding='utf-8') as train_file:
        json.dump(train_data, train_file, ensure_ascii=False, indent=4)
    with PROCESSED_EVAL_PATH.open('w', encoding='utf-8') as eval_file:
        json.dump(eval_data, eval_file, ensure_ascii=False, indent=4)

if __name__ == "__main__":
    load_data("data/raw/train.csv")