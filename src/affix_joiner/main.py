import asyncio
import functools
import inspect
import re
import sys
from inspect import BoundArguments, Signature
from os import path as pth
from os import remove
from pathlib import Path

import aiohttp
import click
import pyperclip
import requests
import validators.url as validate_url
from click import command, option
from click_option_group import RequiredMutuallyExclusiveOptionGroup, optgroup
from requests.exceptions import HTTPError, RequestException
from requests.models import Response

DOMAIN_RE = re.compile(r"^(?:[a-zA-Z0-9-]+\.)+[a-zA-Z]{2,}(?:/.*)?$")


def clean_target_url(func):
    sign: Signature = inspect.signature(func)

    @functools.wraps(func)
    def wrapper(*args, **kwargs):
        bound_args: BoundArguments = sign.bind(*args, **kwargs)
        bound_args.apply_defaults()

        url: str = bound_args.arguments.get("url")
        cleaned = url.strip().removeprefix("http://").removeprefix("https://").strip()
        if not DOMAIN_RE.match(cleaned):
            cleaned = ""
        bound_args.arguments["url"] = cleaned
        return func(*bound_args.args, **bound_args.kwargs)

    return wrapper


def write_file(file_path: str, contents: list[str]) -> None:
    try:
        with open(file=file_path, mode="w") as file:
            if file.writable():
                print(f"Writing Output to, {file_path}.")
                file.writelines(contents)
                if pth.exists(path=file_path):
                    print(f"Content successfully written to {file_path}.")
                else:
                    print(f"File does not exist after writing to '{file_path}'.")
    except OSError:
        print("Insufficient permissions to write file.")


@clean_target_url
def get_protocol(url: str) -> str | None:
    if not url:
        return None
    clean_url: str = url

    http_protocols: tuple[str, str] = ("http://", "https://")
    try:
        response: Response = requests.head(
            url=f"{http_protocols[0]}{clean_url}", allow_redirects=True, timeout=5
        )
        response.raise_for_status()
        if response.url.startswith(http_protocols[1]):
            return f"{http_protocols[1]}{clean_url}"
        return f"{http_protocols[0]}{clean_url}"

    except ConnectionError:
        print(f"Network or DNS error for '{clean_url}'")
        return None
    except HTTPError:
        print(f"The website '{clean_url}' returned an error status.")
        return None
    except RequestException as e:
        print(f"Failed to check '{clean_url}': {e}")
        return None

    return None


@command()
@optgroup.group(
    "Input Source",
    cls=RequiredMutuallyExclusiveOptionGroup,
    help="Choose one type of input source",
)
@optgroup.option(
    "-c",
    "--extract-clipboard",
    help="The text is extracted from a clipboard and is processed line by line.",
    type=bool,
    default=False,
    is_flag=True,
)
@optgroup.option(
    "-f",
    "--extract-file",
    help="The text is extracted from a text file and is processed line by line.",
    type=click.Path(resolve_path=True, exists=True, path_type=Path),
)
@optgroup.group(
    "Affix Pattern",
    cls=RequiredMutuallyExclusiveOptionGroup,
    help="Choose any one type of affix pattern",
)
@optgroup.option(
    "-p",
    "--prefix",
    help="The affix text will be considered as a prefix",
    is_flag=True,
    default=False,
)
@optgroup.option(
    "-s",
    "--suffix",
    help="The affix text will be considered as a suffix",
    is_flag=True,
    default=False,
)
@optgroup.group(
    "Affix Source",
    cls=RequiredMutuallyExclusiveOptionGroup,
    help="Choose any one affix source",
)
@optgroup.option(
    "-a", "--affix", help="The text to join as an affix", type=str, default=""
)
@optgroup.option(
    "-w",
    "--web",
    is_flag=True,
    default=False,
    help="The URL text will be considered to be websites",
)
@option("-o", "--output", help="The path of the output text file", default="", type=str)
@option(
    "-l",
    "--copy-output",
    help="Copies the output to the clipboard",
    default=False,
    is_flag=True,
    type=bool,
)
def main(
    affix: str,
    extract_clipboard: bool,
    extract_file: Path,
    prefix: bool,
    suffix: bool,
    web: bool,
    output: str,
    copy_output: bool,
) -> None:
    try:
        contents: list[str] = []
        result_list: list[str] = []

        if extract_clipboard:
            contents = pyperclip.paste().splitlines()
        if extract_file:
            with open(extract_file, "r") as file:
                contents = file.readlines()
        if affix:
            for line in contents:
                line = line.replace(affix, "")
                if prefix:
                    result_list.append(affix + line)
                elif suffix:
                    result_list.append(line + affix)

        if web:
            web_inter: str | None = ""
            for line in contents:
                if bool(validate_url(f"{'http://'}{line}")) or bool(validate_url(line)):
                    web_inter = get_protocol(line)
                    if web_inter:
                        result_list.append(get_protocol(line))
                else:
                    print("Invalid url")
                    sys.exit()

        if output:
            if pth.exists(output):
                overwrite_check_counter: int = 0
                while overwrite_check_counter < 3:
                    overwrite_check: str = input(
                        f"File, '{output}' already exists. Do you want to overwrite? [y/n] "
                    ).lower()
                    if overwrite_check == "n":
                        print("Exiting due to the failure of overwrite permission.")
                        sys.exit()
                    elif overwrite_check == "y":
                        remove(output)
                        write_file(file_path=output, contents=contents)
                        break
                    else:
                        overwrite_check_counter += 1
            else:
                write_file(file_path=output, contents=contents)

        if copy_output:
            pyperclip.copy("\n".join(result_list))
            print("Result copied to clipboard.")

        print("Exiting Naturally.")
    except KeyboardInterrupt:
        print("Exiting due to keyboard interrupt.")


if __name__ == "__main__":
    main()
