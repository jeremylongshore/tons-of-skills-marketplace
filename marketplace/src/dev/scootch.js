// Development only. Mounts the Scootch review panel beside the page so a reviewer can mark up
// the running site. The dev-only integration in astro.config.mjs is the one place that loads
// this file; `astro build` never does, and scripts/check-dev-tools-absent.mjs proves the built
// site holds none of it (no Scootch, no React).
import { createElement } from 'react';
import { createRoot } from 'react-dom/client';
import Scootch from 'scootch';

const host = document.createElement('div');
host.id = 'scootch-dev-root';
document.body.appendChild(host);
createRoot(host).render(createElement(Scootch));
