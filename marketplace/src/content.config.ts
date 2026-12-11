import { defineCollection, z } from 'astro:content';
import { glob } from 'astro/loaders';

const pluginsCollection = defineCollection({
  loader: glob({ pattern: '**/*.json', base: './src/content/plugins' }),
  schema: z.object({
    name: z.string(),
    description: z.string(),
    version: z.string(),
    category: z.enum([
      'automation',
      'business-tools',
      'devops',
      'code-analysis',
      'debugging',
      'ai-ml-assistance',
      'frontend-development',
      'security',
      'testing',
      'documentation',
      'performance',
      'database',
      'cloud-infrastructure',
      'accessibility',
      'mobile',
      'skill-enhancers',
      'other',
    ]),
    keywords: z.array(z.string()),
    author: z.object({
      name: z.string(),
      email: z.string().email().optional(),
      url: z.string().url().optional(),
    }),
    featured: z.boolean().optional().default(false),
    repository: z.string().url().optional(),
    license: z.string().optional(),
    installation: z.string(),
    features: z.array(z.string()).optional(),
    requirements: z.array(z.string()).optional(),
    screenshots: z.array(z.string()).optional(),
  }),
});

const playbooksCollection = defineCollection({
  loader: glob({ pattern: '**/*.md', base: './src/content/playbooks' }),
  schema: z.object({
    title: z.string(),
    description: z.string(),
    category: z.string(),
    featured: z.boolean().optional().default(false),
    order: z.number().int().nonnegative().optional(),
    tags: z.array(z.string()).optional().default([]),
    prerequisites: z.array(z.string()).optional().default([]),
    relatedPlaybooks: z.array(z.string()).optional().default([]),
  }),
});

const blogCollection = defineCollection({
  loader: glob({ pattern: '**/*.md', base: './src/content/blog' }),
  schema: z.object({
    title: z.string(),
    description: z.string(),
    date: z.string(),
    version: z.string().optional(),
    tags: z.array(z.string()).optional().default([]),
    featured: z.boolean().optional().default(false),
  }),
});

const blogPostsCollection = defineCollection({
  loader: glob({ pattern: '**/*.md', base: './src/content/blog-posts' }),
  schema: z.object({
    title: z.string(),
    description: z.string(),
    date: z.string(),
    tags: z.array(z.string()).optional().default([]),
    featured: z.boolean().optional().default(false),
    // Absolute canonical URL of the ORIGINAL article. These posts are syndicated
    // copies of startaitools.com pages; without this the dual-published copy
    // self-canonicalises and the two properties compete for the same keywords.
    // Absent = the post is native here and self-canonicalises correctly.
    canonical: z.string().url().optional(),
  }),
});

const docsCollection = defineCollection({
  loader: glob({ pattern: '**/*.md', base: './src/content/docs' }),
  schema: z.object({
    title: z.string(),
    description: z.string(),
    section: z.enum(['getting-started', 'concepts', 'guides', 'reference', 'ecosystem']),
    order: z.number(),
    keywords: z.array(z.string()).optional().default([]),
    officialLinks: z.array(z.object({ title: z.string(), url: z.string() })).optional().default([]),
    relatedDocs: z.array(z.string()).optional().default([]),
  }),
});

export const collections = {
  plugins: pluginsCollection,
  playbooks: playbooksCollection,
  blog: blogCollection,
  'blog-posts': blogPostsCollection,
  docs: docsCollection,
};
