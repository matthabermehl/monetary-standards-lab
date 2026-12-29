"""Run or verify the complete sequential development screen."""
from argparse import ArgumentParser
from pathlib import Path
from .runner import design, execute, modules, verify


def main():
    parser = ArgumentParser(description=__doc__)
    parser.add_argument('action', choices=('design', 'run', 'verify'))
    parser.add_argument('directory', type=Path)
    args = parser.parse_args()
    engines = modules()
    if args.action == 'verify':
        print(verify(args.directory, engines), 'rows verified')
    elif args.action == 'run':
        execute(args.directory, engines)
    else:
        print(design(args.directory, engines)['total'], 'planned cases')


if __name__ == '__main__':
    main()
