"""Download attributed Blender test videos and extract reproducible shuffled inputs."""
import hashlib
import json
from pathlib import Path
import shutil
import subprocess
import zipfile

import cv2


SOURCES = [
    ('bunny', 'tuning', 'https://download.blender.org/peach/bigbuckbunny_movies/BigBuckBunny_320x180.mp4.zip', 60, '(c) copyright 2008, Blender Foundation / www.bigbuckbunny.org', 'https://peach.blender.org/about/'),
    ('sintel', 'heldout', 'https://download.blender.org/durian/trailer/sintel_trailer-480p.mp4', 20, '(c) copyright Blender Foundation | www.sintel.org', 'https://durian.blender.org/sharing/'),
]


def main():
    root = Path('benchmarks/data')
    root.mkdir(parents=True, exist_ok=True)
    manifest_path = root / 'manifest.json'
    entries = json.loads(manifest_path.read_text()) if manifest_path.exists() else []
    entries = [entry for entry in entries if entry['source'] not in {'bunny','sintel'}]
    for name, split, url, seconds, attribution, license_url in SOURCES:
        video = root / (name + '.mp4')
        if not video.exists():
            print(f'Downloading {name}', flush=True)
            temporary = video.with_suffix('.download')
            subprocess.run(['curl', '--fail', '--location', '--max-time', '180', '--output', str(temporary), url], check=True)
            if url.endswith('.zip'):
                with zipfile.ZipFile(temporary) as archive:
                    member = next(item for item in archive.namelist() if item.endswith('.mp4'))
                    with archive.open(member) as source, video.open('wb') as output:
                        shutil.copyfileobj(source, output)
                temporary.unlink()
            else:
                temporary.replace(video)
        digest = hashlib.sha256(video.read_bytes()).hexdigest()
        for count in (30,100,300):
            directory = root / f'{name}-{count}'
            directory.mkdir(exist_ok=True)
            capture = cv2.VideoCapture(str(video))
            capture.set(cv2.CAP_PROP_POS_MSEC, seconds*1000)
            names = []
            try:
                for index in range(count):
                    ok, image = capture.read()
                    if not ok:
                        raise ValueError(f'Cannot extract {count} frames from {name}')
                    filename = hashlib.sha256(f'{name}:{seconds}:{index}'.encode()).hexdigest()[:16] + '.png'
                    cv2.imwrite(str(directory / filename), image)
                    names.append(filename)
            finally:
                capture.release()
            reference = root / f'{name}-{count}-order.txt'
            reference.write_text('\n'.join(names)+'\n', encoding='utf-8')
            entries.append({'source':name, 'split':split, 'kind':'existing-animation', 'directory':str(directory), 'reference':str(reference), 'frames':count, 'start_seconds':seconds, 'provenance':url, 'video_sha256':digest, 'attribution':attribution, 'license':'CC BY 3.0', 'license_url':license_url})
    manifest_path.write_text(json.dumps(entries, indent=2), encoding='utf-8')


if __name__ == '__main__':
    main()
