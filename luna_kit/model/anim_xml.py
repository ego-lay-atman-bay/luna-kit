"""Read the game's animation event XML (``MeshList`` / ``AnimationList``).

The file is an XML fragment with two top-level sections.  ``MeshList`` declares
which meshes may be toggled per rig, and ``AnimationList`` contains the frames
that change eye expressions, blinking and sub-object visibility.
"""
from dataclasses import dataclass, field
from typing import Literal

try:
    from lxml import etree
except ImportError as e:
    e.add_note('xml dependencies not found')
    raise e

from ..file_utils import PathOrBinaryFile
from ..xml import parse_xml


EyeMode = Literal['None', 'Open', 'Closed', 'Happy', 'Frown']
EYE_MODES: frozenset[str] = frozenset({'None', 'Open', 'Closed', 'Happy', 'Frown'})


@dataclass(frozen=True)
class SubObject:
    """A mesh declared as toggleable for one rig."""
    id: str
    name: str
    default_visible: bool


@dataclass(frozen=True)
class EyeSet:
    """An eye expression change; blinking keeps its own timer in the game."""
    mode: EyeMode
    enable_blink: bool


@dataclass(frozen=True)
class SubObjectEvent:
    """A single ``SubObject`` visibility write."""
    id: str
    visible: bool


@dataclass(frozen=True)
class FrameEvents:
    index: int
    eye_set: EyeSet | None = None
    subobjects: tuple[SubObjectEvent, ...] = ()


@dataclass(frozen=True)
class AnimationEvents:
    name: str
    frames: tuple[FrameEvents, ...] = ()


@dataclass
class AnimXml:
    """Parsed event document.

    ``subobjects`` is keyed by the model name used by the game (for example
    ``pony_type01_derpy_lod1``).  Duplicate ``Animation`` declarations are
    merged and their frames sorted by index, matching the native parser.
    """
    subobjects: dict[str, tuple[SubObject, ...]] = field(default_factory=dict)
    animations: dict[str, tuple[FrameEvents, ...]] = field(default_factory=dict)

    def find_subobjects(self, model_stem: str) -> tuple[SubObject, ...] | None:
        """Look up a model, falling back to ``_lod0`` through ``_lod2``."""
        result = self.subobjects.get(model_stem)
        if result is not None:
            return result

        prefix, separator, lod = model_stem.rpartition('_lod')
        if separator and lod.isdigit():
            for index in range(3):
                result = self.subobjects.get(f'{prefix}_lod{index}')
                if result is not None:
                    return result
        return None

    def frames_for(self, name: str) -> tuple[FrameEvents, ...]:
        return self.animations.get(name, ())


def read_anim_xml(file: PathOrBinaryFile) -> AnimXml:
    """Read an event XML file, path or binary stream."""
    return parse_anim_xml(parse_xml(file))


def parse_anim_xml(root: etree._Element) -> AnimXml:
    """Parse an already parsed XML fragment (optionally wrapped in a root)."""
    subobjects: dict[str, list[SubObject]] = {}
    animations: dict[str, list[FrameEvents]] = {}

    for section in root:
        tag = _local_name(section)
        if tag == 'MeshList':
            _read_mesh_list(section, subobjects)
        elif tag == 'AnimationList':
            _read_animation_list(section, animations)

    return AnimXml(
        subobjects = {name: tuple(values) for name, values in subobjects.items()},
        animations = {name: tuple(sorted(values, key=lambda frame: frame.index))
                      for name, values in animations.items()},
    )


def _local_name(element: etree._Element) -> str | None:
    tag = element.tag
    if not isinstance(tag, str):
        return None
    return tag.rsplit('}', 1)[-1]


def _required(element: etree._Element, name: str, context: str) -> str:
    value = element.get(name)
    if not value:
        raise ValueError(f'Missing {name} in {context}')
    return value


def _flag(element: etree._Element, name: str, context: str, *,
          default: bool | None = None) -> bool:
    value = element.get(name)
    if value is None:
        if default is None:
            raise ValueError(f'Missing {name} in {context}')
        return default
    if value == '0':
        return False
    if value == '1':
        return True
    raise ValueError(f'Invalid {name} value {value!r} in {context}')


def _read_mesh_list(section: etree._Element, result: dict[str, list[SubObject]]) -> None:
    for model in section:
        name = _local_name(model)
        if name is None:
            continue
        if name in result:
            raise ValueError(f'Duplicate MeshList entry for {name!r}')

        values: list[SubObject] = []
        for item in model:
            if _local_name(item) != 'SubObject':
                continue
            context = f'SubObject of {name!r}'
            values.append(SubObject(
                id=_required(item, 'ID', context),
                name=_required(item, 'Name', context),
                default_visible=_flag(item, 'DefaultVisible', context),
            ))
        result[name] = values


def _read_animation_list(section: etree._Element, result: dict[str, list[FrameEvents]]) -> None:
    for animation in section:
        if _local_name(animation) != 'Animation':
            continue
        name = _required(animation, 'Name', 'Animation')
        frames: list[FrameEvents] = []
        for frame in animation:
            if _local_name(frame) != 'Frame':
                continue
            index_value = _required(frame, 'Index', f'Frame of {name!r}')
            try:
                index = int(index_value)
            except ValueError:
                raise ValueError(
                    f'Invalid Frame Index value {index_value!r} in {name!r}'
                ) from None
            if index < 0:
                raise ValueError(f'Negative Frame Index {index} in {name!r}')

            eye_set = None
            subobjects: list[SubObjectEvent] = []
            ids: set[str] = set()
            for event in frame:
                tag = _local_name(event)
                if tag == 'EyeSet':
                    if eye_set is not None:
                        raise ValueError(f'Duplicate EyeSet in {name!r} frame {index}')
                    context = f'EyeSet in {name!r} frame {index}'
                    mode = _required(event, 'Open', context)
                    if mode not in EYE_MODES:
                        raise ValueError(
                            f'Invalid Open value {mode!r} in {context}'
                        )
                    # The native reader treats a missing EnableBlink as enabled.
                    eye_set = EyeSet(mode, _flag(event, 'EnableBlink', context,
                                                 default=True))
                elif tag == 'SubObject':
                    context = f'SubObject in {name!r} frame {index}'
                    event_id = _required(event, 'ID', context)
                    if event_id in ids:
                        raise ValueError(
                            f'Duplicate SubObject {event_id!r} in {name!r} frame {index}'
                        )
                    ids.add(event_id)
                    subobjects.append(SubObjectEvent(
                        event_id,
                        _flag(event, 'Show', context),
                    ))
                # Special, InteractReaction, Emitter and unknown events are not
                # visibility controllers and are intentionally ignored here.
            frames.append(FrameEvents(index, eye_set, tuple(subobjects)))
        result.setdefault(name, []).extend(frames)
