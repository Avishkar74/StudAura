"""Fill the LOCAL database with demo learning data for one signed-in user.

    docker compose exec backend python -m app.scripts.seed_demo --email you@example.com

Log in to the app once first (that creates your user row). Safe to rerun: it replaces its own demo
paths (same title and description) and your notes/progress/revisions on the demo videos.
AI data (memories, chats, embeddings) is left for the app to create as you use it.
"""

import argparse
import asyncio
from datetime import UTC, date, datetime, timedelta

from sqlalchemy import delete, select
from sqlalchemy.dialects.postgresql import insert

from app.core.settings import settings
from app.db import get_sessionmaker
from app.models import (
    LearningGoal,
    LearningPath,
    LearningPathVideo,
    NoteChunk,
    RevisionItem,
    User,
    Video,
    VideoNote,
    VideoProgress,
    ViewingSession,
)

# Real, public videos (ids checked against YouTube oEmbed). Titles and channels as published.
VIDEOS = {
    "HtSuA80QTyo": ("Lecture 1: Algorithmic Thinking, Peak Finding", "MIT OpenCourseWare"),
    "0IAPZzGSbME": ("1. Introduction to Algorithms", "Abdul Bari"),
    "kPRA0W1kECg": ("15 Sorting Algorithms in 6 Minutes", "Timo Bingmann"),
    "Hoixgm4-P4M": ("Quick sort in 4 minutes", "Michael Sambol"),
    "pcKY4hjDrxk": ("5.1 Graph Traversals - BFS & DFS", "Abdul Bari"),
    "oBt53YbR9Kk": (
        "Dynamic Programming - Learn to Solve Algorithmic Problems",
        "freeCodeCamp.org",
    ),
    "vBURTt97EkA": ("Introduction to Operating Systems", "Neso Academy"),
    "26QPDBe-NB8": ("Operating Systems: Crash Course Computer Science #18", "CrashCourse"),
    "yK1uBHPdp30": ("Operating Systems Course for Beginners", "freeCodeCamp.org"),
    "HXV3zeQKqGY": ("SQL Tutorial - Full Database Course for Beginners", "freeCodeCamp.org"),
    "ztHopE5Wnpc": (
        "Database Design Course - Learn how to design and plan a database",
        "freeCodeCamp.org",
    ),
    "4cWkVbC2bNE": ("Database Systems - Cornell University Course", "freeCodeCamp.org"),
}

PATHS = [
    (
        "Data Structures & Algorithms",
        "Interview prep: complexity, sorting, graphs, DP.",
        ["HtSuA80QTyo", "0IAPZzGSbME", "kPRA0W1kECg", "Hoixgm4-P4M", "pcKY4hjDrxk", "oBt53YbR9Kk"],
    ),
    (
        "Operating Systems",
        "Processes, threads, scheduling and synchronisation.",
        ["vBURTt97EkA", "26QPDBe-NB8", "yK1uBHPdp30"],
    ),
    (
        "Databases (DBMS)",
        "SQL, schema design and normalisation.",
        ["HXV3zeQKqGY", "ztHopE5Wnpc", "4cWkVbC2bNE"],
    ),
]

NOTES = {
    "HtSuA80QTyo": """<h2>Peak finding</h2><p>A peak is an element not smaller than its neighbours.
A 1D array always has a peak. Linear scan is O(n); binary search on the slope is O(log n):
look at the middle, if the left neighbour is bigger go left, if the right is bigger go right,
otherwise the middle is a peak.</p><p>2D peak finding: pick the middle column, find its global max,
compare with left/right neighbours and recurse into one half. O(n log n).</p>""",
    "0IAPZzGSbME": """<h2>Asymptotic notation</h2><p>Big-O is an upper bound,
Big-Omega a lower bound, Big-Theta a tight bound.
Order of growth: 1 &lt; log n &lt; n &lt; n log n &lt; n^2 &lt; 2^n &lt; n!.</p>
<p>An algorithm must be finite, definite, and produce at least one output. Priori analysis is
independent of hardware; posteriori analysis measures real runs.</p>""",
    "kPRA0W1kECg": """<h2>Sorting overview</h2><ul><li>Bubble, insertion, selection: O(n^2).
Insertion sort is fast on nearly sorted data and is stable.</li><li>Merge sort: O(n log n) always,
stable, needs O(n) extra memory.</li><li>Heap sort: O(n log n), in place, not stable.</li>
<li>Radix sort is not comparison based: O(d·(n+k)).</li></ul>""",
    "Hoixgm4-P4M": """<h2>Quicksort</h2><p>Pick a pivot, partition so smaller items go left and
larger go right, then recurse on both sides. Average O(n log n), worst case O(n^2) when the pivot
is always the smallest or largest (already sorted input with first-element pivot).
Randomised pivot or median-of-three avoids that. Quicksort is in place but not stable.</p>""",
    "pcKY4hjDrxk": """<h2>BFS vs DFS</h2><p>BFS uses a queue and visits level by level; it finds
shortest paths in unweighted graphs. DFS uses a stack (or recursion) and goes deep first; it is
used for topological sort, cycle detection and connected components.</p><p>Both are O(V + E)
with an adjacency list.</p>""",
    "vBURTt97EkA": """<h2>What an OS does</h2><p>The operating system manages hardware and gives
programs services: process management, memory management, file systems, I/O and protection.
The kernel runs in privileged mode; programs ask it for work through system calls.</p>""",
    "26QPDBe-NB8": """<h2>Processes, threads and locks</h2><p>A process has its own address
space; threads share the address space of their process. A race condition happens when two
threads update shared data at the same time.</p><p>A mutex lets only one thread hold the lock at a
time. A semaphore is a counter that allows up to N holders. Deadlock needs four conditions:
mutual exclusion, hold and wait, no preemption, circular wait.</p>""",
    "HXV3zeQKqGY": """<h2>SQL basics</h2><p>SELECT ... FROM ... WHERE ... ORDER BY. JOINs: INNER
keeps matching rows only, LEFT keeps every row of the left table. GROUP BY with aggregate
functions (COUNT, SUM, AVG); HAVING filters groups after grouping, WHERE filters rows before.</p>
<p>A primary key is unique and not null; a foreign key points at another table's key.</p>""",
    "ztHopE5Wnpc": """<h2>Normalisation</h2><p>1NF: atomic values, no repeating groups. 2NF: 1NF and
no partial dependency on part of a composite key. 3NF: 2NF and no transitive dependency
(non-key column depending on another non-key column). BCNF: every determinant is a candidate
key.</p><p>Denormalise only on purpose, for read performance.</p>""",
}

# video -> (status, position seconds, days since last watched)
PROGRESS = {
    "HtSuA80QTyo": ("COMPLETED", 2900, 9),
    "0IAPZzGSbME": ("COMPLETED", 1000, 4),
    "kPRA0W1kECg": ("NEEDS_REVISION", 380, 12),
    "Hoixgm4-P4M": ("COMPLETED", 240, 2),
    "pcKY4hjDrxk": ("IN_PROGRESS", 640, 0),
    "vBURTt97EkA": ("COMPLETED", 700, 6),
    "26QPDBe-NB8": ("NEEDS_REVISION", 600, 15),
    "yK1uBHPdp30": ("IN_PROGRESS", 1800, 1),
    "HXV3zeQKqGY": ("COMPLETED", 15000, 22),
    "ztHopE5Wnpc": ("IN_PROGRESS", 3600, 3),
}

# video -> days from today the revision is due (negative = overdue)
REVISIONS = {"kPRA0W1kECg": -3, "26QPDBe-NB8": 0, "HXV3zeQKqGY": 4}

# (days ago, video, minutes watched) for the goal widget and weekly review
SESSIONS = [
    (0, "pcKY4hjDrxk", 14),
    (0, "Hoixgm4-P4M", 4),
    (1, "yK1uBHPdp30", 30),
    (2, "Hoixgm4-P4M", 8),
    (3, "ztHopE5Wnpc", 45),
    (4, "0IAPZzGSbME", 17),
    (5, "yK1uBHPdp30", 22),
    (6, "vBURTt97EkA", 12),
]


async def seed(email: str) -> None:
    async with get_sessionmaker()() as db:
        user = (await db.scalars(select(User).where(User.email == email))).first()
        if user is None:
            raise SystemExit(f"No user with email {email!r}. Log in to the app once, then rerun.")
        uid = user.id

        await db.execute(
            insert(Video)
            .values(
                [
                    {
                        "youtube_video_id": yt,
                        "title": t,
                        "channel_title": ch,
                        "thumbnail_url": f"https://i.ytimg.com/vi/{yt}/hqdefault.jpg",
                        "metadata_fetched_at": datetime.now(UTC),
                    }
                    for yt, (t, ch) in VIDEOS.items()
                ]
            )
            .on_conflict_do_nothing(index_elements=["youtube_video_id"])
        )
        ids = dict(
            (
                await db.execute(
                    select(Video.youtube_video_id, Video.id).where(
                        Video.youtube_video_id.in_(VIDEOS)
                    )
                )
            ).all()
        )
        vids = list(ids.values())

        # Rerun: drop what an earlier run made (path videos go with their path).
        for title, desc, _ in PATHS:
            await db.execute(
                delete(LearningPath).where(
                    LearningPath.user_id == uid,
                    LearningPath.title == title,
                    LearningPath.description == desc,
                )
            )
        for model in (VideoProgress, ViewingSession, NoteChunk, VideoNote, RevisionItem):
            await db.execute(delete(model).where(model.user_id == uid, model.video_id.in_(vids)))

        now = datetime.now(UTC)
        today = date.today()
        for title, desc, yts in PATHS:
            path = LearningPath(user_id=uid, title=title, description=desc)
            db.add(path)
            await db.flush()
            db.add_all(
                LearningPathVideo(learning_path_id=path.id, video_id=ids[yt], position=i)
                for i, yt in enumerate(yts)
            )
        for yt, body in NOTES.items():
            db.add(VideoNote(user_id=uid, video_id=ids[yt], body=body))
        for yt, (status, pos, ago) in PROGRESS.items():
            watched = now - timedelta(days=ago)
            done = status in ("COMPLETED", "NEEDS_REVISION")
            db.add(
                VideoProgress(
                    user_id=uid,
                    video_id=ids[yt],
                    learning_status=status,
                    last_position_seconds=pos,
                    last_watched_at=watched,
                    ever_completed_at=watched if done else None,
                )
            )
        for yt, days in REVISIONS.items():
            db.add(RevisionItem(user_id=uid, video_id=ids[yt], due_at=today + timedelta(days=days)))
        for ago, yt, minutes in SESSIONS:
            start = (now - timedelta(days=ago, hours=1)).replace(second=0, microsecond=0)
            db.add(
                ViewingSession(
                    user_id=uid,
                    video_id=ids[yt],
                    started_at=start,
                    ended_at=start + timedelta(minutes=minutes),
                    watched_seconds=minutes * 60,
                    idempotency_key=f"demo:{uid}:{ids[yt]}:{start.isoformat()}",
                )
            )
        await db.execute(
            insert(LearningGoal)
            .values(user_id=uid, daily_target_minutes=30, timezone="Asia/Kolkata")
            .on_conflict_do_nothing(index_elements=["user_id"])
        )
        await db.commit()
    print(
        f"Seeded {len(PATHS)} paths, {len(VIDEOS)} videos, {len(NOTES)} notes, "
        f"{len(REVISIONS)} revisions, {len(SESSIONS)} viewing sessions."
    )


def main() -> None:
    parser = argparse.ArgumentParser(description=__doc__.splitlines()[0])
    parser.add_argument("--email", required=True, help="the email you log in with")
    args = parser.parse_args()
    if "supabase" in settings.DATABASE_URL:
        raise SystemExit("Refusing to seed a Supabase database. Run it inside docker compose.")
    asyncio.run(seed(args.email))


if __name__ == "__main__":
    main()
