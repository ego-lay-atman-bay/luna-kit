"""Synthetic animation-event XML tests; no game assets are required."""
import unittest

from luna_kit.model.anim_xml import (
    EyeSet,
    SubObject,
    SubObjectEvent,
    read_anim_xml,
)


XML = b'''<?xml version="1.0" encoding="ascii"?>
<MeshList>
  <pony_type01_derpy_lod1>
    <SubObject ID="box" Name="prop_derpbox" DefaultVisible="0"/>
    <SubObject ID="eyesright" Name="pro_derpeyes_r" DefaultVisible="1"/>
  </pony_type01_derpy_lod1>
</MeshList>
<AnimationList>
  <Animation Name="idle">
    <Frame Index="15">
      <EyeSet Open="Happy" EnableBlink="0"/>
      <SubObject ID="box" Show="1"/>
    </Frame>
    <Frame Index="2">
      <EyeSet Open="Open" EnableBlink="1"/>
    </Frame>
    <Frame Index="4">
      <Special Name="ignored"/>
      <Emitter ID="ignored"/>
    </Frame>
  </Animation>
  <Animation Name="idle">
    <Frame Index="6">
      <SubObject ID="eyesright" Show="0"/>
    </Frame>
  </Animation>
</AnimationList>
'''


class AnimXmlTests(unittest.TestCase):
    def test_reads_subobjects_and_merges_animations(self):
        result = read_anim_xml(XML)

        self.assertEqual(result.subobjects['pony_type01_derpy_lod1'], (
            SubObject('box', 'prop_derpbox', False),
            SubObject('eyesright', 'pro_derpeyes_r', True),
        ))
        self.assertEqual(len(result.animations['idle']), 4)
        self.assertEqual([frame.index for frame in result.animations['idle']],
                         [2, 4, 6, 15])
        self.assertEqual(result.animations['idle'][0].eye_set,
                         EyeSet('Open', True))
        self.assertEqual(result.animations['idle'][1].eye_set, None)
        self.assertEqual(result.animations['idle'][2].subobjects,
                         (SubObjectEvent('eyesright', False),))
        self.assertEqual(result.animations['idle'][1].subobjects, ())
        self.assertEqual(result.animations['idle'][3].eye_set,
                         EyeSet('Happy', False))
        self.assertEqual(result.animations['idle'][3].subobjects,
                         (SubObjectEvent('box', True),))

    def test_enable_blink_defaults_to_true_and_lod_lookup_falls_back(self):
        result = read_anim_xml(
            b'<AnimationList><Animation Name="a"><Frame Index="0">'
            b'<EyeSet Open="Closed"/></Frame></Animation></AnimationList>'
        )
        self.assertEqual(result.animations['a'][0].eye_set,
                         EyeSet('Closed', True))
        self.assertIsNone(result.find_subobjects('unknown'))

        result = read_anim_xml(XML)
        self.assertEqual(result.find_subobjects('pony_type01_derpy_lod2'),
                         result.subobjects['pony_type01_derpy_lod1'])
        self.assertIsNone(result.find_subobjects('pony_type01_derpy_lod1_extra'))

    def test_rejects_invalid_core_records(self):
        invalid = [
            b'<MeshList><m><SubObject ID="x" Name="n"/></m></MeshList>',
            b'<MeshList><m><SubObject ID="x" Name="n" DefaultVisible="2"/></m></MeshList>',
            b'<MeshList><m></m><m></m></MeshList>',
            b'<AnimationList><Animation Name="a"><Frame Index="-1"/></Animation></AnimationList>',
            b'<AnimationList><Animation Name="a"><Frame Index="x"/></Animation></AnimationList>',
            b'<AnimationList><Animation Name="a"><Frame Index="0">'
            b'<EyeSet Open="Blue"/></Frame></Animation></AnimationList>',
            b'<AnimationList><Animation Name="a"><Frame Index="0">'
            b'<EyeSet Open="Open"/><EyeSet Open="Closed"/></Frame></Animation></AnimationList>',
            b'<AnimationList><Animation Name="a"><Frame Index="0">'
            b'<SubObject ID="x" Show="1"/><SubObject ID="x" Show="0"/>'
            b'</Frame></Animation></AnimationList>',
        ]
        for data in invalid:
            with self.subTest(data=data):
                with self.assertRaises(ValueError):
                    read_anim_xml(data)


if __name__ == '__main__':
    unittest.main()
