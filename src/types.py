from dataclasses import dataclass, asdict
from typing import Optional, List
from datetime import datetime


@dataclass
class GroupMember:
    telegram_username: str
    telegram_userhandle: str


@dataclass
class GroupExport:
    group_name: str
    members: List[GroupMember]
    exported_at: str
    total_members: int

    def to_dict(self):
        return {
            "group_name": self.group_name,
            "members": [asdict(m) for m in self.members],
            "exported_at": self.exported_at,
            "total_members": self.total_members,
        }


@dataclass
class ChatInfo:
    id: int
    title: str
    username: Optional[str]
    is_group: bool


class Config:
    def __init__(
        self,
        api_id: int,
        api_hash: str,
        phone: str,
        output_dir: str = "./exports",
        delay_ms: int = 2000,
        jitter_ms: int = 1000,
        max_groups: int = 0,
        max_members_per_group: int = 0,
        dry_run: bool = False,
    ):
        self.api_id = api_id
        self.api_hash = api_hash
        self.phone = phone
        self.output_dir = output_dir
        self.delay_ms = delay_ms
        self.jitter_ms = jitter_ms
        self.max_groups = max_groups
        self.max_members_per_group = max_members_per_group
        self.dry_run = dry_run
