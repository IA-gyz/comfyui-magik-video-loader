import { app } from '../../scripts/app.js';
import { ensureLargeNavigation } from './load_video/large_navigation.mjs?v=21';

app.registerExtension({
  name: 'Magik.VideoLoader.LargeNavigation.21',
  nodeCreated(node) { ensureLargeNavigation(node); },
  loadedGraphNode(node) { ensureLargeNavigation(node); },
});
queueMicrotask(() => {
  for (const node of app.graph?._nodes || []) ensureLargeNavigation(node);
});
console.info('[Magik Video Loader] Large navigation v21 loaded (84px arrows + 1st button)');
