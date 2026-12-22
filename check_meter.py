"""Exercise real FFmpeg and LiteRT using generated signals, without posting test media."""
from pathlib import Path
import subprocess
import tempfile
import unittest


class ClipChecks(unittest.TestCase):
    def test_alignment(self):
        from clip_meter import measure
        with tempfile.TemporaryDirectory() as temp:
            import numpy as np
            path = Path(temp)/'synthetic.mkv'
            video = Path(temp)/'pixels.gray'
            samples = Path(temp)/'tone.s16'
            video.write_bytes(bytes(64*64*8)+b'\xff'*(64*64*16))
            tone = np.sin(np.arange(16000)*2*np.pi*440/16000)*14000
            samples.write_bytes(np.pad(tone.astype('<i2'),(16000,16000)).tobytes())
            args = ['ffmpeg','-nostdin','-loglevel','error','-f','rawvideo','-pixel_format','gray',
                    '-video_size','64x64','-framerate','8','-i',str(video),'-f','s16le','-ar','16000',
                    '-ac','1','-i',str(samples),'-c:v','ffv1','-threads','1','-c:a','pcm_s16le',str(path)]
            subprocess.run(args,check=True,timeout=15)
            result = measure(path,Path('yamnet.tflite'))
            self.assertEqual(result['cuts'],[1.0])
            self.assertTrue(result['audio']['nearCuts'])
            self.assertEqual(len(result['audio']['quiet']),2)
            self.assertIn('classes',result['audio'])
            silent = Path(temp)/'silent.mkv'
            subprocess.run(['ffmpeg','-loglevel','error','-i',str(path),'-an','-c:v','copy',
                            str(silent)],check=True,timeout=15)
            self.assertEqual(measure(silent,Path('yamnet.tflite'))['audio']['status'],'missing_or_undecodable')


if __name__=='__main__':
    unittest.main()
