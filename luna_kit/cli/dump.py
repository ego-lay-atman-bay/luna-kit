from ..console import console
from ._actions import GlobFiles
from .cli import CLI, CLICommand

@CLI.register_command
class DumpCommand(CLICommand):
    COMMAND = 'dump'
    HELP = "Dump all files in .ark files, as well as put them all in a more readable format."

    @classmethod
    def build_args(cls, parser):
        parser.add_argument(
            'files',
            action = GlobFiles,
            nargs = '+',
            help = 'Input .ark files',
        )

        parser.add_argument(
            '-o', '--output',
            dest = 'output',
            help = 'Output folder for dumped files',
            default = '{dir}/{name}',
        )

        parser.add_argument(
            '-k', '--key', '--keys',
            help = 'Provide extra aes keys as hex strings to test against',
            dest = 'aes_keys',
            nargs = '+',
            default = [],
        )

        parser.add_argument(
            '-m', '--metadata',
            help = 'Path to an already-decrypted metadata binary file to use instead of the metadata block in the .ark file',
            dest = 'metadata',
            default = None,
        )

        parser.add_argument(
            '-i', '--ignore-errors',
            dest = 'ignore_errors',
            action = 'store_true',
            help = 'ignore errors',
        )

        parser.add_argument(
            '-f', '--filter',
            dest = 'filter',
            help = 'Filter extracted files based on glob pattern',
            nargs = '+',
            default = [],
        )

        parser.add_argument(
            '-e', '--skip-encrypted',
            dest = 'skip_encrypted',
            action = 'store_true',
            help = 'Skip extracting encrypted files',
        )

        parser.add_argument(
            '-a', '--no-atlas',
            dest = 'atlas',
            action = 'store_false',
            help = "Don't split texatlas files",
        )

        parser.add_argument(
            '-l', '--no-loc',
            dest = 'loc',
            action = 'store_false',
            help = "Don't convert .loc files",
        )

        parser.add_argument(
            '-lf', '--loc-format',
            dest = 'loc_format',
            choices = ['json', 'csv'],
            help = '.loc converted file format',
            default = 'json',
        )

        parser.add_argument(
            '-j', '--no-json',
            dest = 'json',
            action = 'store_false',
            help = "Don't format json files",
        )

        parser.add_argument(
            '-ji', '--json-indent',
            dest = 'json_indent',
            type = int,
            default = 2,
            help = 'Json indent level',
        )

        parser.add_argument(
            '-x', '--no-xml',
            dest = 'xml',
            action = 'store_false',
            help = "Don't format xml files",
        )

        parser.add_argument(
            '-p', '--no-pvr',
            dest = 'pvr',
            action = 'store_false',
            help = "Don't convert pvr files",
        )

        parser.add_argument(
            '-pf', '--pvr-format',
            dest = 'pvr_format',
            help = 'pvr file format',
            default = 'png',
        )
    
    @classmethod
    def run_command(cls, args):
        from typing import Iterable, Optional, Sequence, Union, overload, Literal
        from rich.progress import (
            BarColumn,
            MofNCompleteColumn,
            Progress,
            ProgressType,
            TextColumn,
            TimeRemainingColumn,
        )

        import os
        from fnmatch import fnmatch
        from glob import glob
        import charset_normalizer
        from ..safe_format import safe_format
        from ..ark import ARK, BadARKFile
        from ..ark_filename import sort_ark_filenames
        from ..xml import parse_xml, tostring
        from ..texatlas import TexAtlas
        from ..loc import LOC
        from ..pvr import PVR
        import json
        import csv

        COLUMNS = [
            TextColumn("[progress.description]{task.description}"),
            BarColumn(),
            MofNCompleteColumn(),
            TimeRemainingColumn(),
        ]

        def track(
            sequence: Union[Iterable[ProgressType], Sequence[ProgressType]],
            total: Optional[float] = None,
            description: str = 'Working...',
            transient: bool = False,
        ):
            progress = Progress(
                *COLUMNS,
                console = console,
                transient = transient,
            )

            with progress:
                yield from progress.track(
                    sequence = sequence,
                    description = description,
                )

        # maps absolute output path -> output folder it was extracted into,
        # for every file that was extracted from the specified arks
        extracted_files: dict[str, str] = {}

        @overload
        def get_extracted(extension: str, with_parent: Literal[True]) -> list[tuple[str, str]]: ...
        @overload
        def get_extracted(extension: str, with_parent: Literal[False] = False) -> list[str]: ...
        def get_extracted(extension: str, with_parent: bool = False) -> list[str] | list[tuple[str, str]]:
            extension = extension.lower()
            matches = [
                (folder, path) for path, folder in extracted_files.items()
                if path.lower().endswith(extension) and os.path.isfile(path)
            ]
            if with_parent:
                return matches
            return [path for _, path in matches]

        base_output = os.path.expanduser(args.output)

        filenames: list[str] = args.files
        arks: list[str] = []

        for filename in filenames:
            if os.path.isdir(filename):
                arks.extend(glob(os.path.join(filename, '*.ark')))
            elif os.path.isfile(filename):
                arks.append(filename)
        
        if len(arks) == 0:
            console.print('[red]No ark files found[/]')
            return
        
        

        try:
            arks = sort_ark_filenames(arks)
        except:
            console.print_exception()
            console.print('[red]Could not sort files[/]')
            arks.sort()
        
        aes_keys: list[bytes] = [bytes.fromhex(key) for key in args.aes_keys]
        metadata_file: str | None = os.path.expanduser(args.metadata) if args.metadata else None

        console.print('Extracting ark files')

        for ark_filename in arks:
            ark_filename = os.path.abspath(ark_filename)
            folder = os.path.abspath(safe_format(
                base_output,
                name = os.path.splitext(os.path.basename(ark_filename))[0],
                dir = os.path.dirname(ark_filename),
            ))
            try:
                with ARK(ark_filename, aes_key = aes_keys, metadata_file = metadata_file) as ark:
                    for file_metadata in track(
                        ark.infolist(),
                        description = os.path.basename(ark_filename),
                        transient = True,
                    ):
                        
                        if args.filter and (not next(
                            (True for f in args.filter if fnmatch(file_metadata.filename, f)),
                            False
                        )):
                            continue
                        if args.skip_encrypted and (file_metadata.encrypted or file_metadata.aes_encrypted):
                            continue
                        try:
                            ark.extract(file_metadata, folder)
                            extracted_files[os.path.normpath(os.path.join(
                                folder,
                                file_metadata.filename,
                            ))] = folder
                        except Exception as e:
                            e.add_note(f'filename: {file_metadata.filename}')
                            if args.ignore_errors:
                                console.print(e)
                            else:
                                raise e
            except (BadARKFile, ValueError):
                console.print(f'[red]"{ark_filename}" not an ark file[/]')
            except Exception as e:
                e.add_note(f'ark: {os.path.basename(ark_filename)}')
                raise e
            
        if args.loc:
            console.print('Converting loc files')
            loc_files = get_extracted('.loc')

            for loc_filename in track(
                loc_files,
                description = 'Converting...',
                transient = True,
            ):
                loc = LOC(loc_filename)
                loc_output = os.path.splitext(loc_filename)[0] + f'.{args.loc_format}'
                match args.loc_format:
                    case 'json':
                        loc.export(loc_output, indent = args.json_indent)
                    case 'csv':
                        with open(loc_output, 'w', newline = '', encoding = 'utf-8') as csvfile:
                            writer = csv.writer(csvfile)
                            writer.writerow(['key', 'string'])
                            writer.writerows(loc.items())
                
                timestamp = os.path.getmtime(loc_filename)
                os.utime(loc_output, (timestamp, timestamp))
            
        if args.json:
            console.print('Formatting json files')
            json_files = get_extracted('.json')
            json_files.extend(get_extracted('.oh'))
            
            for json_filename in track(
                json_files,
                description = 'Formatting...',
                transient = True,
            ):
                encoding = charset_normalizer.from_path(json_filename).best().encoding
                timestamp = os.path.getmtime(json_filename)

                with open(json_filename, 'r+', encoding = encoding) as file:
                    data = json.load(file)
                    file.seek(0)
                    file.truncate()
                    json.dump(
                        data,
                        file,
                        indent = None if args.json_indent == 0 else args.json_indent,
                        ensure_ascii = False,
                    )
                
                os.utime(json_filename, (timestamp, timestamp))
        
        if args.xml:
            console.print('Formatting xml file')
            xml_files = get_extracted('.xml')

            for xml_filename in track(
                xml_files,
                description = 'Formatting...',
                transient = True,
            ):
                root, encoding = parse_xml(xml_filename, with_encoding = True)
                timestamp = os.path.getmtime(xml_filename)
                with open(xml_filename, 'wb') as file:
                    file.write(tostring(
                        root,
                        xml_declaration = True,
                        encoding = encoding,
                        pretty_print = True,
                    ))
                
                os.utime(xml_filename, (timestamp, timestamp))
    
        if args.atlas:
            console.print('Splitting texatlas files')
            atlas_files = get_extracted('.texatlas', with_parent = True)

            with Progress(*COLUMNS, console = console, transient = True) as progress:
                atlas_progress = progress.add_task('Splitting...')
                files_progress = progress.add_task('Splitting...', total = len(atlas_files))

                for atlas_folder, atlas_filename in atlas_files:
                    timestamp = os.path.getmtime(atlas_filename)
                    try:
                        atlas = TexAtlas(atlas_filename)
                    except Exception as e:
                        e.add_note(f'texatlas: {atlas_filename}')
                        if args.ignore_errors:
                            console.print(e)
                            progress.update(files_progress, advance = 1)
                            continue
                        raise

                    progress.update(
                        atlas_progress,
                        description = os.path.basename(atlas_filename),
                        total = len(atlas),
                        completed = 0,
                    )
                    for image in atlas.images:
                        try:
                            image_filename = os.path.join(atlas_folder, image.filename)
                            if not os.path.exists(image_filename):
                                os.makedirs(os.path.dirname(image_filename), exist_ok = True)
                                image.image.save(image_filename)
                                os.utime(image_filename, (timestamp, timestamp))
                        except Exception as e:
                            e.add_note(f'texatlas: {atlas_filename}')
                            e.add_note(f'sprite: {getattr(image, "filename", "<unknown>")}')
                            sprite = getattr(image, 'sprite', None)
                            e.add_note(f'atlas: {getattr(sprite, "atlas", "<unknown>")}')
                            console.print(
                                f'[yellow]Warning:[/] could not extract sprite '
                                f'{getattr(image, "filename", "<unknown>")!r} from '
                                f'{os.path.basename(atlas_filename)}: {e}'
                            )
                            if not args.ignore_errors and not isinstance(e, (FileNotFoundError, OSError)):
                                raise
                        finally:
                            progress.update(atlas_progress, advance = 1)
                    progress.update(files_progress, advance = 1)

        if args.pvr:
            console.print('Converting pvr files')
            pvr_files = get_extracted('.pvr')

            for pvr_file in track(
                pvr_files,
                description = 'Converting...',
                transient = True,
            ):
                if pvr_file.endswith('.alpha.pvr'):
                    continue
                
                output = f'{os.path.splitext(pvr_file)[0]}.{args.pvr_format}'
                if os.path.exists(output):
                    continue
                try:
                    pvr = PVR(pvr_file, external_alpha = True)
                    pvr.save(output)
                    timestamp = os.path.getmtime(pvr_file)
                    os.utime(output, (timestamp, timestamp))

                except Exception as e:
                    e.add_note(f'file: {pvr_file}')
                    raise e
                


        console.print('Finished!')
