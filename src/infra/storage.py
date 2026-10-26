"""Local file storage for caching questions, maps, and experiment results."""

from __future__ import annotations
import os
import json
from pathlib import Path
from typing import Any, Optional
from ..core.models import BoardConfig, TeamConfig


class QuestionStorage:
    """Manages saving and loading question maps locally for fast offline benchmarking."""

    def __init__(self, data_dir: Optional[str | Path] = None):
        if data_dir is None:
            # Default to <repo_root>/data/questions
            self.base_dir = Path(__file__).resolve().parent.parent.parent / "data" / "questions"
        else:
            self.base_dir = Path(data_dir)
        self.base_dir.mkdir(parents=True, exist_ok=True)

    def save_question(
        self,
        question_id: str,
        name: str,
        question_data: dict[str, Any],
        metadata: Optional[dict[str, Any]] = None,
    ) -> Path:
        """Save a question JSON payload to disk."""
        safe_name = name.replace(" ", "_").replace("/", "_")
        file_path = self.base_dir / f"{safe_name}_{question_id}.json"
        payload = {
            "id": question_id,
            "name": name,
            "data": question_data,
            "metadata": metadata or {},
        }
        with open(file_path, "w", encoding="utf-8") as f:
            json.dump(payload, f, indent=2, ensure_ascii=False)
        return file_path

    def list_saved_questions(self) -> list[dict[str, Any]]:
        """List all questions currently cached in data/questions."""
        results = []
        for file in sorted(self.base_dir.glob("*.json")):
            try:
                with open(file, "r", encoding="utf-8") as f:
                    content = json.load(f)
                    results.append({
                        "id": content.get("id"),
                        "name": content.get("name"),
                        "file_path": str(file),
                        "width": content.get("data", {}).get("map", {}).get("width"),
                        "height": content.get("data", {}).get("map", {}).get("height"),
                        "players": content.get("data", {}).get("players"),
                    })
            except Exception:
                continue
        return results

    def load_question(self, identifier: str) -> tuple[BoardConfig, TeamConfig]:
        """Load BoardConfig and TeamConfig by question ID, name, or filename.

        Example: load_question('Q01') or load_question('c57bfe4b-...')
        """
        target_file: Optional[Path] = None

        # Try exact match or substring match in filename
        for file in self.base_dir.glob("*.json"):
            if identifier in file.name:
                target_file = file
                break

        if target_file is None:
            # Search inside contents
            for file in self.base_dir.glob("*.json"):
                try:
                    with open(file, "r", encoding="utf-8") as f:
                        c = json.load(f)
                        if c.get("id") == identifier or c.get("name") == identifier:
                            target_file = file
                            break
                except Exception:
                    continue

        if target_file is None:
            raise FileNotFoundError(f"Question with identifier '{identifier}' not found in {self.base_dir}")

        with open(target_file, "r", encoding="utf-8") as f:
            payload = json.load(f)

        q_data = payload["data"]
        board = BoardConfig.from_dict(q_data)

        # Build team config from teams list if present, else fallback
        team_agents: list[int] = []
        if "teams" in q_data and len(q_data["teams"]) > 0:
            team_agents = [int(a) for a in q_data["teams"][0].get("agents", [])]
        elif "agents" in q_data:
            team_agents = [int(a) for a in q_data.get("agents", [])]
        else:
            team_agents = [0] * board.players

        team_config = TeamConfig(game_id=board.game_id, agents=team_agents)
        return board, team_config
