from .cli import CLI, CLICommand

@CLI.register_command
class KeysCommand(CLICommand):
    COMMAND = 'find_key'
    HELP = 'Find ark file aes key'

    @classmethod
    def build_args(cls, parser):
        parser.add_argument(
            '-i', '--input',
            dest = 'input',
            help = 'Input apk or binary',
            required = True,
        )
    
    @classmethod
    def run_command(cls, args):
        from ..console import console
        from ..find_ark_key import find_aes_key

        input: str = args.input
        key = find_aes_key(input)
        console.print(key.hex())
