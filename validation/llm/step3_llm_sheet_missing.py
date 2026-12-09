"""LLM labels for the families of the blind sheet that have none (9 Dec 2026).

The blind sheet was drawn on 2 Dec from the firms scored on query v6; the LLM labels were then redone
on v7, so the families of firms that left with v7 have no label. This asks gpt-4.1-mini, with the same
three prompts as notebooks/step3_llm_robustness.ipynb (original, A, B; temperature 0, seed 31), only for
those families, and writes validation/step3_llm_sheet_extra_labels.csv (ids and labels only).
The human labels were filled before, so this does not touch the blind test.
"""
import getpass, json, os, time
from concurrent.futures import ThreadPoolExecutor
import pandas as pd
from openai import OpenAI

MODEL, SEED = "gpt-4.1-mini", 31
original = open("validation/llm/prompt_step3.txt", encoding="utf-8").read()
start = original.index("apply these rules exactly:") + len("apply these rules exactly:")
RULES = original[start:original.index("Answer with a JSON object")].strip()
PROMPTS = {
    "original": (original, "Title: {title}\n\nAbstract: {abstract}", "is_bioplastic"),
    "A": ("You are helping a team map the patents of the bioplastics industry.\n"
          "For each patent family you get only its title and abstract. Decide with the rules below "
          "and nothing else:\n\n" + RULES + "\n\nReply only with JSON of this form:\n"
          '{"is_bioplastic": 1 or 0, "reason": "a short sentence naming the rule used"}',
          "Patent title: {title}\nPatent abstract: {abstract}", "is_bioplastic"),
    "B": ("Task: say whether a patent is about a bioplastic.\n"
          "Input: the title and the abstract of one patent family. Use no other knowledge of the patent.\n\n"
          "Rules (the team's labelling guide, then its extra rules):\n\n" + RULES + "\n\n"
          'Output: one JSON object, {"bioplastic": "yes" or "no", "reason": "one short sentence citing the rule"}',
          "TITLE\n{title}\n\nABSTRACT\n{abstract}", "bioplastic"),
}

sheet = pd.read_csv("validation/step3_llm_sheet.csv")
have = set(pd.read_csv("validation/step3_llm_labels.csv")["docdb_family_id"])
todo = sheet[~sheet["docdb_family_id"].isin(have)].reset_index(drop=True)
print(f"{len(todo)} families of the sheet without an LLM label")

if not os.environ.get("OPENAI_API_KEY"):
    os.environ["OPENAI_API_KEY"] = getpass.getpass("OpenAI API key: ")
client = OpenAI()


def ask(name, title, abstract):
    system, user, key = PROMPTS[name]
    msgs = [{"role": "system", "content": system},
            {"role": "user", "content": user.format(title=title, abstract=abstract if isinstance(abstract, str) else "(none)")}]
    for attempt in range(5):
        try:
            r = client.chat.completions.create(model=MODEL, messages=msgs, temperature=0, seed=SEED,
                                               response_format={"type": "json_object"})
            break
        except Exception:
            if attempt == 4:
                raise
            time.sleep(5 * (attempt + 1))
    try:
        v = json.loads(r.choices[0].message.content)[key]
        return int({"yes": 1, "no": 0}.get(str(v).strip().lower(), v))
    except Exception:
        return None


with ThreadPoolExecutor(8) as pool:
    futures = {(i, n): pool.submit(ask, n, r.appln_title, r.appln_abstract)
               for i, r in todo.iterrows() for n in PROMPTS}
    for (i, n), f in futures.items():
        todo.loc[i, n] = f.result()

v = todo[["original", "A", "B"]]
todo["majority"] = (v.sum(axis=1) >= 2).astype(int).where(v.notna().all(axis=1), todo["original"])
out = todo[["docdb_family_id", "original", "A", "B", "majority"]]
out.to_csv("validation/step3_llm_sheet_extra_labels.csv", index=False)
print(f"unparsed: {int(v.isna().sum().sum())}; -> validation/step3_llm_sheet_extra_labels.csv")
