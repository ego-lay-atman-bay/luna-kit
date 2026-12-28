from collections.abc import Iterator
import re
from copy import copy
from dataclasses import dataclass



VERSION_PATTERN = re.compile(r'^(?P<major>\d+)\.(?P<minor>\d+)\.(?P<patch>\d+)(?P<letter>[a-zA-Z]+)$')

@dataclass
class Version:
    """
    Represents a game version, which is comprised of "<major>.<minor>.<patch><letter>",
    e.g. '11.5.0o', '10.4.5b'.

    Examples:
        Use constructor for creating a version from values, e.g.

        ```python
        version = Version(11,5,0,'o')
        ```

        Use `Version.parse()` to parse a version string

        ```python
        version = Version.parse('11.5.0o')
        ```

    Raises:
        ValueError: Failed to parse
    """
    
    major: int
    minor: int
    patch: int
    letter: str

    @classmethod
    def parse(cls, version: 'str | Version'):
        if isinstance(version, Version):
            return copy(version)

        version_match = re.search(VERSION_PATTERN, version)
        if version_match is None:
            raise ValueError(f'Could not parse version {version}')

        version_dict = version_match.groupdict()

        return cls(
            int(version_dict['major']),
            int(version_dict['minor']),
            int(version_dict['patch']),
            version_dict['letter'],
        )

    def __iter__(self) -> Iterator[int | str]:
        return iter((self.major, self.minor, self.patch, self.letter))
    
    def __str__(self) -> str:
        return f'{self.major}.{self.minor}.{self.patch}{self.letter}'
    
    def __format__(self, format_spec: str, /) -> str:
        if not format_spec:
            return str(self)
        
        def replace(match: re.Match) -> str:
            directive = match.group(1)
            match directive:
                case '%': return '%'
                case 'M': return str(self.M)
                case 'm': return str(self.m)
                case 'p': return str(self.p)
                case 'l': return str(self.l)
                case None: return ''
                case _: return f'%{directive}'
        
        return re.sub(r'%(.)', replace, format_spec)
    
    def __lt__(self, other: 'str | Version') -> bool:
        if not isinstance(other, (str, Version)):
            return NotImplemented
        
        if isinstance(other, str):
            try:
                other = Version.parse(other)
            except ValueError:
                # Not a valid version string
                return NotImplemented

        if self.major != other.major:
            return self.major < other.major
        elif self.minor != other.minor:
            return self.minor < other.minor
        elif self.patch != other.patch:
            return self.patch < other.patch
        elif self.letter != other.letter:
            return self.letter < other.letter
        
        return False
    
    def __eq__(self, other: object, /) -> bool:
        if not isinstance(other, (str, Version)):
            return NotImplemented
        
        if isinstance(other, str):
            try:
                other = Version.parse(other)
            except ValueError:
                # Not a valid version string
                return NotImplemented

        return str(self) == str(other)
        

    def __le__(self, other: 'str | Version'):
        if not isinstance(other, (str, Version)):
            return NotImplemented

        return self == other or self < other

    def __gt__(self, other: 'str | Version') -> bool:
        if not isinstance(other, (str, Version)):
            return NotImplemented

        if isinstance(other, str):
            try:
                other = Version.parse(other)
            except ValueError:
                # Not a valid version string
                return NotImplemented

        if self.major != other.major:
            return self.major > other.major
        elif self.minor != other.minor:
            return self.minor > other.minor
        elif self.patch != other.patch:
            return self.patch > other.patch
        elif self.letter != other.letter:
            return self.letter > other.letter

        return False

    def __ge__(self, other: 'str | Version'):
        if not isinstance(other, (str, Version)):
            return NotImplemented

        return self == other or self > other
    
    @property
    def M(self):
        return self.major
    @property
    def m(self):
        return self.minor
    @property
    def p(self):
        return self.patch
    @property
    def l(self):
        return self.letter



@dataclass
class ContentVersion:
    """
    Represents a content version, which is comprised of "<major>.<minor>.<patch>.<revision>",
    e.g. '11.5.0.1', '10.4.5.3'.

    Examples:
        Use constructor for creating a version from values, e.g.

        ```python
        version = ContentVersion(11,5,0,2)
        ```

        Use `ContentVersion.parse()` to parse a version string

        ```python
        version = ContentVersion.parse('11.5.0.2')
        ```

    Raises:
        ValueError: Failed to parse
    """

    major: int
    minor: int
    patch: int
    revision: int

    @classmethod
    def parse(cls, version: 'str | ContentVersion'):
        if isinstance(version, ContentVersion):
            return copy(version)

        split_version = version.split('.')
        if len(split_version) != 4:
            raise ValueError(f'Could not parse version {version}')

        return cls(
            int(split_version[0]),
            int(split_version[1]),
            int(split_version[2]),
            int(split_version[3]),
        )

    def __iter__(self) -> Iterator[int]:
        return iter((self.major, self.minor, self.patch, self.revision))

    def __str__(self) -> str:
        return f'{self.major}.{self.minor}.{self.patch}.{self.revision}'

    def __repr__(self) -> str:
        return f'{self.__class__.__name__}({self})'

    def __hash__(self) -> int:
        return hash((self.major, self.minor, self.patch, self.revision))

    def __eq__(self, other: object, /) -> bool:
        if not isinstance(other, (str, ContentVersion)):
            return NotImplemented

        if isinstance(other, str):
            try:
                other = ContentVersion.parse(other)
            except ValueError:
                # Not a valid version string
                return NotImplemented

        return (
            self.major == other.major and self.minor == other.minor
            and self.patch == other.patch and self.revision == other.revision
        )

    def __lt__(self, other: 'str | ContentVersion') -> bool:
        if not isinstance(other, (str, ContentVersion)):
            return NotImplemented

        if isinstance(other, str):
            try:
                other = ContentVersion.parse(other)
            except ValueError:
                # Not a valid version string
                return NotImplemented

        if self.major != other.major:
            return self.major < other.major
        elif self.minor != other.minor:
            return self.minor < other.minor
        elif self.patch != other.patch:
            return self.patch < other.patch
        elif self.revision != other.revision:
            return self.revision < other.revision

        return False

    def __le__(self, other: 'str | ContentVersion'):
        if not isinstance(other, (str, ContentVersion)):
            return NotImplemented

        return self == other or self < other

    def __gt__(self, other: 'str | ContentVersion') -> bool:
        if not isinstance(other, (str, ContentVersion)):
            return NotImplemented

        if isinstance(other, str):
            try:
                other = ContentVersion.parse(other)
            except ValueError:
                # Not a valid version string
                return NotImplemented

        if self.major != other.major:
            return self.major > other.major
        elif self.minor != other.minor:
            return self.minor > other.minor
        elif self.patch != other.patch:
            return self.patch > other.patch
        elif self.revision != other.revision:
            return self.revision > other.revision

        return False

    def __ge__(self, other: 'str | ContentVersion'):
        if not isinstance(other, (str, ContentVersion)):
            return NotImplemented

        return self == other or self > other
