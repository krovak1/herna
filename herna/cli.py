import sys


def main(argv=None) -> int:
    argv = argv or sys.argv
    if len(argv) >= 3 and argv[1] == "--run":
        from .core import run_and_track
        return run_and_track(argv[2])
    if len(argv) >= 2 and argv[1] in ("-h", "--help"):
        print("herna            – spustí GUI\n"
              "herna SOUBOR     – otevře průvodce instalací (exe/msi/iso/složka/mechanika)\n"
              "herna --run ID   – spustí hru z knihovny (používají ikony v menu)\n"
              "herna --list     – vypíše knihovnu")
        return 0
    if len(argv) >= 2 and argv[1] == "--list":
        from .core import Library
        for g in Library().sorted():
            print(f"{g.id}  {g.name}")
        return 0
    from .gui import main as gui_main
    return gui_main(argv)
