"""API Client for Procon Vietnam 2026 (Hexudon & Team Manager)."""

from __future__ import annotations
import os
import json
from typing import Any, Optional
import requests
from dotenv import load_dotenv

from ..core.models import BoardConfig, TeamConfig, DayState


class ProconClient:
    """HTTP Client interacting with both the Team Manager API and Game Engine API."""

    TIMEOUT = 10.0  # seconds per request; a hung request must not eat a day's response window

    def __init__(
        self,
        base_url: Optional[str] = None,
        account: Optional[str] = None,
        password: Optional[str] = None,
        token: Optional[str] = None,
        team_id: Optional[int] = None,
        no_proxy: Optional[bool] = None,
        verify_ssl: Optional[bool] = None,
    ):
        load_dotenv()
        self.base_url = (base_url or os.getenv("PROCON_BASE_URL", "https://hexudon.hairbui76.id.vn")).rstrip("/")
        self.account = account or os.getenv("PROCON_ACCOUNT")
        self.password = password or os.getenv("PROCON_PASSWORD")
        self.token: Optional[str] = token or os.getenv("PROCON_TOKEN")
        self.team_id: Optional[int] = team_id or (int(os.getenv("PROCON_TEAM_ID")) if os.getenv("PROCON_TEAM_ID") else None)
        self.no_proxy: bool = (
            bool(no_proxy)
            if no_proxy is not None
            else os.getenv("PROCON_NO_PROXY", "").strip().lower() in ("1", "true", "yes")
        )
        self.verify_ssl: bool = (
            bool(verify_ssl)
            if verify_ssl is not None
            else os.getenv("PROCON_VERIFY_SSL", "1").strip().lower() not in ("0", "false", "no")
        )

        self.session = requests.Session()
        if self.no_proxy:
            self.session.trust_env = False
        if not self.verify_ssl:
            self.session.verify = False
            import urllib3
            urllib3.disable_warnings(urllib3.exceptions.InsecureRequestWarning)
        self.session.headers.update({
            "User-Agent": "Mozilla/5.0 (Macintosh; Intel Mac OS X 10_15_7) AppleWebKit/537.36 (KHTML, like Gecko)",
            "Content-Type": "application/json",
            "Accept": "application/json",
        })
        self.session.request = self._with_timeout(self.session.request)

    def _with_timeout(self, request):
        def wrapped(method, url, **kwargs):
            kwargs.setdefault("timeout", self.TIMEOUT)
            return request(method, url, **kwargs)
        return wrapped

    def ensure_authenticated(self) -> str:
        """Ensure client has a valid token, auto-signing in if needed."""
        if not self.token or not self.team_id:
            self.signin()
        assert self.token is not None
        return self.token

    def signin(self, account: Optional[str] = None, password: Optional[str] = None) -> dict[str, Any]:
        """Sign in via /manager/api/team/signin to obtain JWT Token."""
        acc = account or self.account
        pwd = password or self.password
        if not acc or not pwd:
            raise ValueError("Account and password are required to sign in.")

        url = f"{self.base_url}/manager/api/team/signin"
        resp = self.session.post(url, json={"account": acc, "password": pwd})
        resp.raise_for_status()

        data = resp.json()
        self.token = data.get("token")
        # Keep a team id given by PROCON_TEAM_ID when the sign-in response does not carry one.
        self.team_id = data.get("id") or self.team_id
        return data

    def _get_manager_headers(self) -> dict[str, str]:
        token = self.ensure_authenticated()
        return {"Authorization": token}

    def _get_game_headers(self) -> dict[str, str]:
        token = self.ensure_authenticated()
        return {"Authorization": f"Bearer {token}"}

    def _manager_get(self, endpoint: str, params: Optional[dict[str, Any]] = None) -> Any:
        """Manager API GET with one automatic re-signin retry on HTTP 401 when credentials exist."""
        url = f"{self.base_url}/manager/api/{endpoint}"
        resp = self.session.get(url, params=params, headers=self._get_manager_headers())
        if resp.status_code == 401 and self.account and self.password:
            self.signin()
            resp = self.session.get(url, params=params, headers=self._get_manager_headers())
        resp.raise_for_status()
        res_json = resp.json()
        if isinstance(res_json, dict) and "data" in res_json:
            return res_json["data"]
        return res_json

    def get_matches(self) -> list[dict[str, Any]]:
        """Fetch list of all active matches."""
        return self._manager_get("match")

    def get_questions(self, match_id: int) -> list[dict[str, Any]]:
        """Fetch all questions for a given match."""
        return self._manager_get("question", params={"match[eq_id]": match_id})

    def format_game_id(self, question_id: str) -> str:
        """Format game_id with team_id suffix (e.g., '{question_id}:{team_id}')."""
        if ":" in question_id:
            return question_id
        if self.team_id:
            return f"{question_id}:{self.team_id}"
        return question_id

    def get_board(self, game_id: str) -> BoardConfig:
        """Fetch board configuration from game engine."""
        formatted_id = self.format_game_id(game_id)
        url = f"{self.base_url}/api/game/board"
        resp = self.session.get(
            url,
            params={"game_id": formatted_id},
            headers=self._get_game_headers(),
        )
        resp.raise_for_status()
        data = resp.json()
        return BoardConfig.from_dict(data)

    def get_config(self, game_id: str) -> TeamConfig:
        """Fetch team-specific configuration (e.g. agent starting positions)."""
        formatted_id = self.format_game_id(game_id)
        url = f"{self.base_url}/api/game/config"
        resp = self.session.get(
            url,
            params={"game_id": formatted_id},
            headers=self._get_game_headers(),
        )
        resp.raise_for_status()
        data = resp.json()
        return TeamConfig.from_dict(data)

    def select_agent_types(self, game_id: str, types: list[int]) -> dict[str, Any]:
        """Select types for each agent: 0 for Patrol, 1 for Refuel."""
        formatted_id = self.format_game_id(game_id)
        url = f"{self.base_url}/api/game/agent-types"
        resp = self.session.post(
            url,
            json={"game_id": formatted_id, "types": types},
            headers=self._get_game_headers(),
        )
        resp.raise_for_status()
        return resp.json()

    def get_day(self, game_id: str) -> DayState:
        """Fetch day status, agent positions, fuels, and traffics."""
        formatted_id = self.format_game_id(game_id)
        url = f"{self.base_url}/api/game/day"
        resp = self.session.get(
            url,
            params={"game_id": formatted_id},
            headers=self._get_game_headers(),
        )
        resp.raise_for_status()
        data = resp.json()
        return DayState.from_dict(data)

    def submit_actions(
        self,
        game_id: str,
        day: int,
        actions: list[list[int]],
        is_practice: bool = True,
    ) -> dict[str, Any]:
        """Submit actions for all agents for a given day."""
        formatted_id = self.format_game_id(game_id)
        endpoint = "/api/game/practice/actions" if is_practice else "/api/game/actions"
        url = f"{self.base_url}{endpoint}"
        resp = self.session.post(
            url,
            json={"game_id": formatted_id, "day": day, "actions": actions},
            headers=self._get_game_headers(),
        )
        resp.raise_for_status()
        return resp.json()

    def practice_reset(self, game_id: str) -> dict[str, Any]:
        """Reset a practice game session back to Day 1."""
        formatted_id = self.format_game_id(game_id)
        url = f"{self.base_url}/api/game/practice/reset"
        resp = self.session.post(
            url,
            json={"game_id": formatted_id},
            headers=self._get_game_headers(),
        )
        resp.raise_for_status()
        return resp.json()

    def get_score(self, game_id: str) -> dict[str, Any]:
        """Read final or current practice score."""
        formatted_id = self.format_game_id(game_id)
        url = f"{self.base_url}/api/game/practice/score"
        resp = self.session.get(
            url,
            params={"game_id": formatted_id},
            headers=self._get_game_headers(),
        )
        resp.raise_for_status()
        return resp.json()

    # Raw game endpoints for the live (clock-driven) match. They return (HTTP status, JSON body) instead of
    # raising, because 409 "not open yet" and 4xx "invalid plan" are normal answers during a match.

    def _game_get(self, endpoint: str, game_id: str) -> tuple[int, Any]:
        return self._game_request("get", endpoint, params={"game_id": game_id})

    def _game_post(self, endpoint: str, body: dict[str, Any]) -> tuple[int, Any]:
        return self._game_request("post", endpoint, json=body)

    def _game_request(self, method: str, endpoint: str, **kwargs: Any) -> tuple[int, Any]:
        """A game call; on 401 (token expired mid-match) signs in again once and retries, when the
        account and password are known. Without this a long match would poll 401 until it ends."""
        url = f"{self.base_url}/api/game/{endpoint}"
        resp = self.session.request(method, url, headers=self._get_game_headers(), **kwargs)
        if resp.status_code == 401 and self.account and self.password:
            self.signin()
            resp = self.session.request(method, url, headers=self._get_game_headers(), **kwargs)
        return resp.status_code, _json_or_text(resp)

    def game_state(self, game_id: str) -> tuple[int, Any]:
        """status (selecting_agents / in_progress / finished), day, day_deadline_in, selection_deadline_in,
        and every team's agents, stock and distinct_types."""
        return self._game_get("state", game_id)

    def game_config(self, game_id: str) -> tuple[int, Any]:
        """Full map, spots, days, fuel and our start cells. Served during the agent-kind window, when
        /api/game/board still answers 409 (docs/evidence/2026-10-31_live_match_flow.md)."""
        return self._game_get("config", game_id)

    def game_day(self, game_id: str) -> tuple[int, Any]:
        """Current day: agents, traffic, endsAt. 409 before the first day opens."""
        return self._game_get("day", game_id)

    def download_replay(self, game_id, destination):
        """Stream a finished game's optional replay without retaining all frames in RAM."""
        url = f"{self.base_url}/api/game/replay"
        for attempt in range(2):
            with self.session.get(url, params={"game_id": game_id}, headers=self._get_game_headers(),
                                  stream=True) as response:
                if response.status_code == 401 and attempt == 0 and self.account and self.password:
                    self.signin()
                    continue
                response.raise_for_status()
                if "json" not in response.headers.get("Content-Type", ""):
                    raise ValueError("BTC chưa trả replay JSON.")
                with destination.open("wb") as stream:
                    for block in response.iter_content(128 * 1024):
                        stream.write(block)
                return

    def game_result(self, game_id: str) -> tuple[int, Any]:
        return self._game_get("result", game_id)

    def game_select_types(self, game_id: str, types: list[int]) -> tuple[int, Any]:
        return self._game_post("agent-types", {"game_id": game_id, "types": types})

    def game_submit(self, game_id: str, day: int, actions: list[list[int]]) -> tuple[int, Any]:
        return self._game_post("actions", {"game_id": game_id, "day": day, "actions": actions})


def _json_or_text(resp: requests.Response) -> Any:
    try:
        return resp.json()
    except ValueError:
        return resp.text
