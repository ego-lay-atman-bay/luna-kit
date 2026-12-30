from argparse import ArgumentParser, Namespace
from typing import Literal

from rich.progress import (BarColumn, MofNCompleteColumn, TextColumn,
                           TimeRemainingColumn, track)

from ..console import console, track
from ._actions import GlobFiles
from .cli import CLI, CLICommand


@CLI.register_command
class ARKParser(CLICommand):
    COMMAND = 'ark'
    HELP = 'Extract .ark files'
    
    @classmethod
    def build_args(cls, parser: ArgumentParser):
        subcommand = parser.add_subparsers(
            title = 'Action',
            dest = 'action',
        )

        info = subcommand.add_parser(
            'info',
            help = 'Get info about an ark file(s)',
        )

        list_ = subcommand.add_parser(
            'list',
            help = 'List all files in an ark file',
        )

        list_.add_argument(
            '-f', '--filter', '--files',
            dest = 'filter',
            nargs = '+',
            help = 'Only list these files. Can be glob pattern.'
        )

        list_.add_argument(
            '--verify',
            dest = 'verify',
            action = 'store_true',
            help = 'Verify files are intact',
        )

        extract = subcommand.add_parser(
            'extract',
            help = 'Extract ark files',
        )

        extract.add_argument(
            '-o', '--output',
            dest = 'output',
            help = 'Output folder. Defaults to the ark filename. You can add {name} for the ark filename.',
        )

        extract.add_argument(
            '-i', '--ignore-errors',
            dest = 'ignore_errors',
            help = "Don't exit on error",
            action = 'store_true',
        )

        extract.add_argument(
            '-f', '--filter', '--files',
            dest = 'filter',
            nargs = '+',
            help = 'Only extract these files. Can be glob pattern.'
        )

        extract.add_argument(
            '--force',
            dest = 'force',
            action = 'store_true',
            help = "Always extract",
        )

        extract.add_argument(
            '-e', '--skip-encrypted',
            dest = 'skip_encrypted',
            action = 'store_true',
            help = 'Skip extracting encrypted files',
        )

        for action in [info, list_, extract]:
            action.add_argument(
                'files',
                nargs = '+',
                help = 'input .ark files',
                action = GlobFiles,
            )
            
            action.add_argument(
                '-k', '--key', '--keys',
                help = 'Provide extra aes keys as hex strings to test against',
                dest = 'aes_keys',
                nargs = '+',
                default = [],
            )

            action.add_argument(
                '-m', '--metadata',
                help = 'Path to an already-decrypted metadata binary file to use instead of the metadata block in the .ark file',
                dest = 'metadata',
                default = None,
            )

        create = subcommand.add_parser(
            'create',
            help = 'Create an ark file',
        )

        add = subcommand.add_parser(
            'add',
            help = 'Add files to an ark file',
        )

        for action in [create, add]:
            action.add_argument(
                'input_files',
                nargs = '+',
                help = 'input files/folders to add. Will stript dirnames.',
                # action = GlobFiles,
            )

            action.add_argument(
                '-t', '--use-system-timestamps',
                dest = 'use_system_timestamps',
                action = 'store_true',
                help = 'Use the last modified time on files instead of the current date.',
            )

            action.add_argument(
                '-o', '--output',
                dest = 'output',
                help = 'Output .ark file.',
                required = True,
            )

            action.add_argument(
                '-v', '--game-version',
                dest = 'game_version',
                help = "Set game version for the output.",
            )

        
    
    @classmethod
    def run_command(cls, args: Namespace):
        import fnmatch
        import os
        from glob import glob

        from ..ark import ARK, BadARKFile
        from ..ark_filename import sort_ark_filenames
        from ..utils import approximate_size
        from ..version import Version
        

        if args.action in ['info', 'list', 'extract']:
            filenames: list[str] = args.files
            arks: list[str] = []
            aes_keys: list[bytes] = [bytes.fromhex(key) for key in args.aes_keys]
            metadata_file: str | None = os.path.expanduser(args.metadata) if args.metadata else None
            
            for filename in filenames:
                if os.path.isdir(filename):
                    arks.extend(glob(os.path.join(filename, '*.ark')))
                elif os.path.isfile(filename):
                    arks.append(filename)
            
            if not arks:
                console.print('[red]No ark files provided[/]')
                return

            

            if args.action == 'info':
                first = True
                
                for filename in arks:
                    try:
                        with ARK(filename, aes_key = aes_keys, metadata_file = metadata_file) as arkfile:
                            infolist = arkfile.infolist()
    
                            if first:
                                first = False
                            else:
                                console.line()
                            
                            console.print(f'[yellow underline]{filename}[/]')
                            console.print(f'ARK version: {arkfile.ark_version}')
                            console.print(f'Files: {len(infolist):,}')
                            console.print(f'Encrypted files: {len([info for info in infolist if info.encrypted or info.aes_encrypted]):,}')
                            console.print(f'Compressed files: {len([info for info in infolist if info.compressed]):,}')
                            
                            if arkfile.ark_version >= 3:
                                console.print(f'Metadata iv: {arkfile.metadata_iv.hex()}')
                                if arkfile.ark_version >= 5:
                                    console.print(f'AES key: {arkfile.aes_key and arkfile.aes_key.hex()}')
                                    console.print(f'Derived AES key: {arkfile.derived_aes_key}')
                            
                    except (BadARKFile, ValueError):
                        console.print(f'[red]"Could not read {filename}"[/]')
                    except Exception as e:
                        e.add_note(f'ark: {os.path.basename(filename)}')
                        raise e
            
            elif args.action == 'list':
                summary: dict[str, dict[Literal['files', 'errors'], int]] = {}
                
                for filename in arks:
                    ark_name_printed = False
    
    
                    with ARK(filename, aes_key = aes_keys, metadata_file = metadata_file) as ark:
                        for info in ark.infolist():
                            if isinstance(args.filter, list) and not any(fnmatch.fnmatch(info.filename, pattern) for pattern in args.filter):
                                continue
    
                            # Don't show ark name if there's no files to list
                            if not ark_name_printed:
                                console.print(f'[yellow underline]{os.path.basename(filename)}[/]')
                                ark_name_printed = True
    
                            row = [
                                info.filename,
                                approximate_size(info.size),
                                info.timestamp.strftime('%Y-%m-%d %H:%M:%SZ') if info.timestamp else 'Unknown',
                                '[red]compressed[/red]' if info.compressed  else '[green]uncompressed[/green]',
                                '[red]encrypted[/red]' if info.encrypted or info.aes_encrypted else '[green]unencrypted[/green]',
                            ]
    
                            file_summary = summary.setdefault(filename, {
                                'errors': 0,
                                'files': 0,
                            })
    
                            file_summary['files'] += 1
    
                            if args.verify:
                                valid = ark.validate(info)
                                row.append('[green]valid[/green]' if valid else '[red]broken[/red]')
    
                                if not valid:
                                    file_summary['errors'] += 1
    
                            console.print(*row, sep = ', ')
    
                console.line()
                console.print('Summary:')
    
                for filename, file_summary in summary.items():
                    console.print(f'{os.path.basename(filename)}: {file_summary["files"]} files', end = '')
                    if args.verify:
                        style = 'red' if file_summary['errors'] else 'green'
                        console.print(f', [{style}]{file_summary["errors"]} errors[/{style}]')
                    else:
                        console.print()
        
            elif args.action == 'extract':
                try:
                    arks = sort_ark_filenames(arks)
                except:
                    console.print_exception()
                    console.print('[red]Could not smart sort files, sorting alphabetically[/]')
                    arks.sort()
                
                if args.output is None:
                    base_output = './{name}'
                else:
                    base_output: str = args.output
                
                base_output = os.path.abspath(os.path.expanduser(base_output))
    
                for ark_filename in arks:
                    output = base_output.format(name = os.path.splitext(os.path.basename(ark_filename))[0])
                    errors: int = 0
                    skipped: int = 0
                    try:
                        with ARK(ark_filename, aes_key = aes_keys, metadata_file = metadata_file) as ark:
                            console.print(f'Extracting [yellow]{os.path.basename(ark_filename)}[/]')
                            for filename in track(
                                ark.namelist(),
                                description = 'Extracting...',
                                transient = True,
                                columns = [
                                    TextColumn("[progress.description]{task.description}"),
                                    BarColumn(),
                                    MofNCompleteColumn(),
                                    TimeRemainingColumn(),
                                ]
                            ):
                                if isinstance(args.filter, list) and not any(fnmatch.fnmatch(filename, pattern) for pattern in args.filter):
                                    continue
                                if args.skip_encrypted:
                                    info = ark.getinfo(filename)
                                    if info.encrypted or info.aes_encrypted:
                                        skipped += 1
                                        continue
                                try:
                                    ark.extract(
                                        filename,
                                        output,
                                        check_timestamp = not args.force,
                                        check_hash = not args.force,
                                    )
                                except Exception as e:
                                    e.add_note(f'filename: {filename}')
                                    errors += 1
                                    if args.ignore_errors:
                                        console.print(filename, e)
                                    else:
                                        raise e
                        
                        console.print(f'[{"green" if errors == 0 else "yellow"}]Finished with {errors} errors[/]')
                        if skipped:
                            console.print(f'[yellow]Skipped {skipped} encrypted files[/]')
    
                    except Exception as e:
                        e.add_note(f'ark: {os.path.basename(ark_filename)}')
                        raise e
                    
        elif args.action in ['add', 'create']:
            # Parse (and validate) game version before opening ark file
            version: Version | None = Version.parse(args.game_version) if args.game_version else None
            
            output: str = os.path.abspath(os.path.expanduser(args.output))
            os.makedirs(os.path.dirname(output), exist_ok = True)

            mode = 'a' if args.action == 'add' else 'w'

            # list[tuple[filename, arcname]]
            added_files: list[tuple[str, str]] = []

            for filename in args.input_files:
                filename: str
                arcname = None
                if '=' in filename:
                    filename, arcname = filename.rsplit('=', 1)

                filename = os.path.expanduser(filename)

                if os.path.isfile(filename):
                    if arcname is None:
                        arcname = os.path.basename(filename)
                    
                    added_files.append((filename, arcname))
                elif os.path.isdir(filename):
                    if arcname is None:
                        arcname = ''
                    for dirpath, dirnames, filenames in os.walk(filename):
                        for file in filenames:
                            added_files.append((
                                os.path.join(dirpath, file),
                                os.path.join(arcname, os.path.relpath(os.path.join(dirpath, file), filename)),
                            ))
                else:
                    console.print(f'[red]file "{filename}" not found[/]')
            
            if len(added_files) == 0:
                console.print('[red]No files to add[/]')
                return

            with ARK(output, mode) as arkfile:
                if version is not None:
                    arkfile.set_game_version(version)
                
                for inpath, arcname in added_files:
                    arkfile.write(
                        inpath,
                        arcname,
                        use_edit_time = args.use_system_timestamps,
                    )
            
            console.print(f'[green]Added {len(added_files)} files[/]')

