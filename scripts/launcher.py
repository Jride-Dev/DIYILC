import sys

if __name__ == "__main__":
    if '--visual-worker' in sys.argv:
        from diyilc.visual_worker import main as visual_worker
        index=sys.argv.index('--visual-worker')
        raise SystemExit(visual_worker(sys.argv[index+1],sys.argv[index+2]))
    try:
        from diyilc.desktop import main
        main()
    except Exception:
        flag = next((f for f in ("--smoke-test", "--phase5-smoke-test", "--phase6-smoke-test", "--passive-smoke-test", "--phase7-smoke-test", "--phase8-smoke-test", "--phase81-smoke-test", "--phase82-smoke-test", "--phase83-smoke-test", "--phase84-smoke-test", "--phase841-smoke-test", "--phase85-smoke-test", "--phase851-smoke-test", "--phase852-smoke-test", "--phase853-smoke-test", "--phase86-smoke-test", "--phase88a-smoke-test", "--beta-installed-smoke-test") if f in sys.argv), None)
        if flag is None:
            raise
        import json
        import traceback
        from pathlib import Path
        output = Path(sys.argv[sys.argv.index(flag) + 1])
        output.write_text(json.dumps({"success": False, "error": traceback.format_exc()}, indent=2), encoding="utf-8")
        raise SystemExit(1)
