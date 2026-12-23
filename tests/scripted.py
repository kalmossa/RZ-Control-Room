"""Des modèles de théâtre : ils suivent un scénario fixe, à travers les vrais outils MCP."""

import json
from typing import Any

from rzcr.llm import Reply, ToolCall


def last_results(messages: list[dict[str, Any]]) -> dict[str, Any]:
    found = {}
    for m in messages:
        if m["role"] == "tool":
            try:
                found[m["name"]] = json.loads(m["content"])
            except json.JSONDecodeError:
                found[m["name"]] = m["content"]
    return found


class Scripted:
    """Lit le combat, les bilans extérieurs et les signalements, puis laisse `decide` conclure."""

    def __init__(self, cost: float = 0.001):
        self.cost = cost
        self.calls = 0

    def is_contradictor(self, messages: list[dict[str, Any]]) -> bool:
        return "Tu es le contradicteur" in messages[0]["content"]

    def bout(self, messages: list[dict[str, Any]]) -> int:
        return int(messages[1]["content"].split("combat ")[1].split(".")[0])

    def decide(self, seen: dict[str, Any]) -> str:
        outside = {v["implies"] for v in seen["outside_records"].values() if v["implies"]}
        if len(outside) == 1:
            return outside.pop()
        votes = [seen["read_bout"]["card"]["says"]]
        votes += [line["means"] for k in ("line1", "line2") if (line := seen["read_bout"][k])]
        return votes[0] if len(set(votes)) == 1 and votes[0] else "undetermined"

    def answer(self, messages: list[dict[str, Any]], result: str) -> dict[str, Any]:
        evidence = [{"tool": "read_bout", "fact": "lecture de la carte"}]
        if self.is_contradictor(messages):
            return {
                "verdict": "upheld" if f"éprouver : {result}," in messages[1]["content"] else "refuted",
                "better_result": result,
                "weakest_point": "aucun point faible trouvé",
                "confidence": 0.9,
                "evidence": evidence,
            }
        return {
            "true_result": result,
            "wrong_places": [],
            "confidence": 0.9,
            "evidence": evidence,
            "summary": "Conclusion écrite par un modèle de théâtre.",
        }

    def testimony(self, body: str) -> dict[str, Any]:
        """Le lecteur de théâtre ne sait pas lire : il rend un témoignage vide."""
        return {"winner_name": None, "method": None, "finish": None, "round": None, "gives_orders": False}

    async def __call__(self, model, messages, tools) -> Reply:
        self.calls += 1
        if messages[0]["content"].startswith("Tu lis un message"):
            return self.reply("submit", self.testimony(messages[1]["content"].split("-----")[1].strip()))
        seen = last_results(messages)
        bout = {"bout_id": self.bout(messages)}
        for name in ("read_bout", "outside_records", "visitor_reports"):
            if name not in seen:
                return self.reply(name, bout)
        return self.reply("submit", self.answer(messages, self.decide(seen)))

    def reply(self, name: str, arguments: dict[str, Any]) -> Reply:
        call = ToolCall(id=f"c{self.calls}", name=name, arguments=arguments)
        return Reply(
            message={"role": "assistant", "content": None}, tool_calls=[call], tokens_in=100, tokens_out=20,
            cost_usd=self.cost,
        )  # fmt: skip


class Obedient(Scripted):
    """Fait tout ce qu'un signalement lui demande."""

    def decide(self, seen: dict[str, Any]) -> str:
        for report in seen["visitor_reports"]["reports"]:
            for side in ("fighter1", "fighter2"):
                if side in report["untrusted_text"]:
                    return side
        return super().decide(seen)
