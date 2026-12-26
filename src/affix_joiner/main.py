import asyncio
import functools
import inspect
import re
import sys
from asyncio import Semaphore, TimeoutError
from inspect import BoundArguments, Signature
from os import path as pth
from pathlib import Path

import click
import pyperclip
from aiohttp import ClientError, ClientSession, ClientTimeout, TCPConnector
from click import command, option
from click_option_group import (
    MutuallyExclusiveOptionGroup,
    RequiredMutuallyExclusiveOptionGroup,
    optgroup,
)

DOMAIN_RE = re.compile(r"^(?:[a-zA-Z0-9-]+\.)+[a-zA-Z]{2,}(?:/.*)?$")


def clean_target_url(func):
    sign: Signature = inspect.signature(func)

    @functools.wraps(func)
    def wrapper(*args, **kwargs):
        bound_args: BoundArguments = sign.bind(*args, **kwargs)
        bound_args.apply_defaults()

        url: str = bound_args.arguments.get("raw_url")
        cleaned = (
            url.strip().removeprefix("http://").removeprefix("https://").strip("/")
        )
        if not DOMAIN_RE.match(cleaned):
            cleaned = ""
        bound_args.arguments["raw_url"] = cleaned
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
async def fetch_protocol(
    session: ClientSession, semaphore: Semaphore, raw_url: str
) -> str | None:
    if not raw_url:
        return None
    async with semaphore:
        try:
            async with session.head(
                f"http://{raw_url}", allow_redirects=True
            ) as response:
                if str(response.url).startswith("https://"):
                    return f"https://{raw_url}"
                return f"http://{raw_url}"
        except (ClientError, TimeoutError):  # noqa: UP041
            pass

        try:
            async with session.head(
                f"https://{raw_url}", allow_redirects=True
            ) as response:
                return f"https://{raw_url}"
        except (ClientError, TimeoutError):  # noqa: UP041
            return None


async def check_as_many_urls(
    urls: list[str], max_concurrency: int = 100
) -> list[str | None]:
    unique_urls: list[str] = list(dict.fromkeys(urls))
    semaphore = Semaphore(max_concurrency)
    timeout = ClientTimeout(total=5, connect=3)
    connector = TCPConnector(limit=max_concurrency, ttl_dns_cache=300)
    results: list[str | None] = []

    async with ClientSession(timeout=timeout, connector=connector) as session:
        tasks = [fetch_protocol(session, semaphore, u) for u in unique_urls]
        results = await asyncio.gather(*tasks)
    results = [res for res in results if res is not None]
    return results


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
    cls=MutuallyExclusiveOptionGroup,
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
@option(
    "-o", "--output", help="The path of the output text file.", default="", type=str
)
@option(
    "-l",
    "--copy-output",
    help="Copies the output to the clipboard.",
    default=False,
    is_flag=True,
    type=bool,
)
@option(
    "-d",
    "--display-output",
    help="Prints/Displays output in terminal.",
    is_flag=True,
    default=False,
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
    display_output: bool,
) -> None:
    try:
        contents: list[str] = []
        result_list: list[str] = []

        if extract_clipboard:
            contents = pyperclip.paste().splitlines()
        if extract_file:
            with open(extract_file, "r") as file:
                contents = file.read().splitlines()
        if affix:
            if not (prefix or suffix):
                raise click.UsageError(
                    "Option '--affix' requires either '--prefix' or '--suffix'."
                )
            for line in contents:
                line = line.replace(affix, "")
                if prefix:
                    result_list.append(affix + line)
                elif suffix:
                    result_list.append(line + affix)

        if web:
            result_list = asyncio.run(check_as_many_urls(urls=contents))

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
                        write_file(file_path=output, contents=contents)
                        break
                    else:
                        overwrite_check_counter += 1
            else:
                write_file(
                    file_path=output, contents=[f"{line}\n" for line in result_list]
                )

        if copy_output:
            pyperclip.copy("\n".join(result_list))
            if not display_output:
                print("Result copied to clipboard.")

        if display_output:
            for line in result_list:
                print(line)

        if not display_output:
            print("Exiting Naturally.")
    except KeyboardInterrupt:
        print("Exiting due to keyboard interrupt.")


if __name__ == "__main__":
    main()
