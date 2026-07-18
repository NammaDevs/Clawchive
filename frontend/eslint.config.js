import {fileURLToPath} from 'node:url';
import gtsConfig from 'gts/build/src/index.js';
import reactHooks from 'eslint-plugin-react-hooks';
import reactRefresh from 'eslint-plugin-react-refresh';

const tsconfigRootDir = fileURLToPath(new URL('.', import.meta.url));

// Base rules from gts (Google TypeScript Style Guide: ESLint + Prettier),
// layered with React-specific rules for this Vite app. Later entries win, so
// the overrides below replace two gts defaults that assume a plain Node
// project: its CommonJS parsing of eslint.config.js and its hardcoded
// `parserOptions.project`, which we swap for the type-aware project service.
export default [
  {ignores: ['dist/', 'node_modules/']},
  ...gtsConfig,
  reactHooks.configs.flat.recommended,
  reactRefresh.configs.vite,
  {
    files: ['eslint.config.js'],
    languageOptions: {sourceType: 'module'},
  },
  {
    files: ['**/*.{ts,tsx}'],
    languageOptions: {
      parserOptions: {
        project: null,
        projectService: true,
        tsconfigRootDir,
      },
    },
  },
];
