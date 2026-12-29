"""Run the sequential linked study into a new private directory."""
from argparse import ArgumentParser
from .run import run


def main():
    parser = ArgumentParser(description=__doc__)
    parser.add_argument("directory")
    run(parser.parse_args().directory)


if __name__ == "__main__":
    main()
