import sys
from pathlib import Path


def main():
    args = sys.argv[1:]
    if not args or args[0] in ('-h', '--help'):
        print("MatPlotEdit - desktop viewer/editor for Matplotlib .mpe files")
        print("\nCommands:")
        print("  open <file.mpe>   Open figure in the PyQt desktop app")
        print("  info <file.mpe>   Print figure metadata")
        return

    cmd = args[0]
    if len(args) < 2:
        print(f"MatPlotEdit: '{cmd}' requires a file path argument.")
        sys.exit(1)

    filepath = Path(args[1])

    if cmd == 'open':
        from .core import open_viewer
        open_viewer(filepath)

    elif cmd == 'info':
        from .core import load
        try:
            data = load(filepath)
            fig = data.get('figure', {})
            axes = data.get('axes', [])
            print(f"\n{'─'*40}")
            print(f"  MatPlotEdit v{data.get('version','?')}  |  mpl {data.get('matplotlib_version','?')}")
            print(f"{'─'*40}")
            print(f"  File    : {filepath}")
            print(f"  Title   : {fig.get('title','(none)')}")
            print(f"  Size    : {fig.get('width_inches','?')} × {fig.get('height_inches','?')} in")
            print(f"  DPI     : {fig.get('dpi','?')}")
            print(f"  Axes    : {len(axes)}")
            for i, ax in enumerate(axes):
                n_artists = len(ax.get('artists', []))
                print(f"    [{i}] xlim={ax.get('xlim')}  ylim={ax.get('ylim')}  artists={n_artists}")
            print(f"{'─'*40}\n")
        except Exception as e:
            print(f"MatPlotEdit error: {e}")
            sys.exit(1)

    else:
        print(f"MatPlotEdit: Unknown command '{cmd}'. Use --help for usage.")
        sys.exit(1)


if __name__ == '__main__':
    main()


