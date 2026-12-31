from __future__ import annotations

import csv
import os
import pathlib
from dataclasses import dataclass
from typing import Iterator, Mapping, Sequence

from PIL import Image

from .file_utils import PathOrTextFile, open_text_file
from .pvr import PVR
from .utils import posix_path, strToInt


@dataclass(frozen=True, slots=True)
class SpriteInfo:
    filename: str
    atlas: str
    x: int
    y: int
    width: int
    height: int


class TexAtlas(Sequence["Texture"]):
    def __init__(
        self,
        file: PathOrTextFile,
        search_folders: list[str] | None = None,
        smart_search: bool = True,
    ) -> None:
        self.filename = ''
        self._atlas_cache: dict[str, Image.Image] = {}

        if isinstance(file, (str, pathlib.Path)):
            file_path = pathlib.Path(file)
            if file_path.is_file():
                self.filename = str(file_path)

        try:
            with open_text_file(file, 'r', newline='') as csvfile:
                self.sprites: list[SpriteInfo] = [
                    SpriteInfo(
                        filename = line.get('filename', ''),
                        atlas = line.get('atlas', ''),
                        x = strToInt(line.get('x', 0)),
                        y = strToInt(line.get('y', 0)),
                        width = strToInt(line.get('width', 0)),
                        height = strToInt(line.get('height', 0)),
                    )
                    for line in csv.DictReader(
                        csvfile,
                        ['filename', 'atlas', 'x', 'y', 'width', 'height'],
                        delimiter='\t',
                    )
                ]
                
        except FileNotFoundError:
            raise
        except OSError:
            raise
        except csv.Error as e:
            raise ValueError(f'Invalid texatlas file: {file!r}') from e

        if search_folders is None:
            search_folders = ['.']

        self.search_folders = list(search_folders)
        self.smart_search = smart_search

    @property
    def image_info(self) -> list[dict[str, str | int]]:
        """Parsed sprite records as dictionaries (backward-compatible view)."""
        return [
            {
                'filename': sprite.filename,
                'atlas': sprite.atlas,
                'x': sprite.x,
                'y': sprite.y,
                'width': sprite.width,
                'height': sprite.height,
            }
            for sprite in self.sprites
        ]

    @property
    def images(self) -> list["Texture"]:
        """Textures for all sprites.

        Returned textures are lazy: atlas files are resolved/loaded on image access.
        """
        return self.get_images()

    def __len__(self) -> int:
        return len(self.sprites)

    def __iter__(self) -> Iterator["Texture"]:
        for index in range(len(self.sprites)):
            yield self[index]

    def __getitem__(self, index: int) -> "Texture":
        sprite = self.sprites[index]
        return self._texture_for_sprite(sprite)

    def get_images(self) -> list["Texture"]:
        """Return textures for all sprites.

        Atlas files are resolved and loaded on demand per sprite.
        """
        return [self._texture_for_sprite(sprite) for sprite in self.sprites]

    def get_image(self, image_data: Mapping[str, str | int]) -> "Texture":
        sprite = SpriteInfo(
            filename = str(image_data.get('filename', '')),
            atlas = str(image_data.get('atlas', '')),
            x = strToInt(image_data.get('x', 0)),
            y = strToInt(image_data.get('y', 0)),
            width = strToInt(image_data.get('width', 0)),
            height = strToInt(image_data.get('height', 0)),
        )
        return self._texture_for_sprite(sprite)

    def _texture_for_sprite(self, sprite: SpriteInfo) -> "Texture":
        return Texture(self, sprite)

    def _get_atlas_image(self, atlas_name: str) -> tuple[str, Image.Image]:
        atlas_file = self.find_file(atlas_name)
        cache_key = os.path.normcase(os.path.abspath(atlas_file))
        cached = self._atlas_cache.get(cache_key)
        if cached is not None:
            return atlas_file, cached
        
        if atlas_file.lower().endswith('.pvr'):
            atlas_image = PVR(atlas_file).image
        else:
            atlas_image = Image.open(atlas_file)
            atlas_image.load()

        self._atlas_cache[cache_key] = atlas_image
        return atlas_file, atlas_image

    def find_file(self, path: str) -> str:
        pvr_name = os.path.splitext(path)[0] + '.pvr'
        for directory in self.search_folders:
            if os.path.isfile(filename := os.path.join(directory, path)):
                return filename
            if os.path.isfile(filename := os.path.join(directory, pvr_name)):
                return filename

        if self.smart_search and self.filename:
            path_obj = pathlib.Path(path)
            pvr_obj = pathlib.Path(pvr_name)
            filename_path = pathlib.Path(os.path.dirname(self.filename)).absolute()

            while len(filename_path.parts) > 1:
                if os.path.exists(filename := os.path.join(filename_path, path_obj)):
                    return filename
                if os.path.exists(filename := os.path.join(filename_path, pvr_obj)):
                    return filename

                filename_path = filename_path.parent

        raise FileNotFoundError(f'File "{path}" was not found. Try different search folders.')


class Texture():
    def __init__(
        self,
        atlas: TexAtlas | str,
        sprite: SpriteInfo | str | None = None,
        image: Image.Image | str | None = None,
        *,
        dir: str = '.',
    ) -> None:
        # Backward-compatible constructor:
        # Texture(filename, atlas_path, image, dir='.')
        if not isinstance(atlas, TexAtlas):
            filename = str(atlas)
            atlas_path = '' if sprite is None else str(sprite)
            self._atlas = None
            self._sprite = SpriteInfo(
                filename = filename,
                atlas = atlas_path,
                x = 0,
                y = 0,
                width = 0,
                height = 0,
            )
            if isinstance(image, Image.Image):
                self._image = image
            elif image is None:
                self._image = None
            else:
                loaded = Image.open(image)
                loaded.load()
                self._image = loaded
            self._resolved_atlas_file = os.path.join(dir, atlas_path) if atlas_path else None
            self._dir = dir
            return

        if not isinstance(sprite, SpriteInfo):
            raise TypeError('sprite must be a SpriteInfo when atlas is a TexAtlas')

        self._atlas = atlas
        self._sprite = sprite
        self._image = None
        self._resolved_atlas_file = None
        self._dir = None

    @property
    def sprite(self) -> SpriteInfo:
        return self._sprite

    @property
    def filename(self) -> str:
        return self._sprite.filename

    @property
    def atlas_path(self) -> str:
        return self._sprite.atlas

    @property
    def x(self) -> int:
        return self._sprite.x

    @property
    def y(self) -> int:
        return self._sprite.y

    @property
    def width(self) -> int:
        return self._sprite.width

    @property
    def height(self) -> int:
        return self._sprite.height

    @property
    def dir(self) -> str:
        if self._dir is not None and self._atlas is None:
            return posix_path(self._dir)
        atlas_file = self._resolve_atlas_file()
        return posix_path(os.path.dirname(atlas_file))

    def _resolve_atlas_file(self) -> str:
        if self._resolved_atlas_file is None:
            atlas_file, _ = self._atlas._get_atlas_image(self._sprite.atlas)
            self._resolved_atlas_file = atlas_file
        return self._resolved_atlas_file

    @property
    def image(self) -> Image.Image:
        if self._image is None:
            atlas_file, atlas_image = self._atlas._get_atlas_image(self._sprite.atlas)
            self._resolved_atlas_file = atlas_file
            self._image = atlas_image.crop((
                self._sprite.x,
                self._sprite.y,
                self._sprite.x + self._sprite.width,
                self._sprite.y + self._sprite.height,
            ))
        return self._image

    def load(self) -> "Texture":
        """Resolve and load this texture's image."""
        _ = self.image
        return self

    def save(self, filename: str | os.PathLike[str], *args, **kwargs) -> str | os.PathLike[str]:
        os.makedirs(os.path.dirname(os.fspath(filename)), exist_ok=True)
        self.image.save(filename, *args, **kwargs)
        return filename
