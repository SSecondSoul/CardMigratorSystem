"""Reuse the audited full v5 replay, changing only its immutable destination."""
import replay_v5_current_v20 as replay

replay.DEST=replay.RUNS/'v5_parents_v20_guard_full_replay_20261130'

if __name__=='__main__':raise SystemExit(replay.main())
