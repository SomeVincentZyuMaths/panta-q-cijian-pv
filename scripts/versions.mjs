// Keep both the historical no-argument v1 entry point and explicit version selectors.
import path from 'node:path';
export function edition(args = process.argv.slice(2)) {
  if (args.length > 1 || (args.length && !['--v1', '--v2', '--v2.1', '--v2.2'].includes(args[0]))) {
    throw Error('Use one of --v1 (default), --v2, --v2.1, --v2.2');
  }
  const id = args[0]?.slice(2) || 'v1';
  return {
    id,
    renderer: path.join('scripts', id, id === 'v1' ? 'render.py' : id === 'v2' ? 'film.py' : 'preview.py'),
    requirements: path.join('scripts', id === 'v1' ? 'v1' : 'v2', 'requirements.txt'),
    movie: sec => path.join('output', id, id === 'v1' ? `此间·一江八景-${sec}秒样片.mp4` : `此间·云起时-${id}-${sec}秒样片.mp4`),
  };
}
