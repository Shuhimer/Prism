import {memo} from 'react';
import ReactMarkdown, {type Components} from 'react-markdown';
import remarkGfm from 'remark-gfm';
import './markdownView.css';

const plugins = [remarkGfm];
const reportComponents: Components = {
  table: ({children}) => (
    <div className="markdown-table-scroll">
      <table>{children}</table>
    </div>
  ),
};
// Uploaded/linked images are an authored dashboard feature. Agent replies do not fetch images.
const agentComponents: Components = {...reportComponents, img: () => null};

/** Memoizing keeps previous replies out of Markdown parsing as the analyst types. */
export const MarkdownView = memo(function MarkdownView({
  children,
  allowImages = false,
}: {children: string; allowImages?: boolean}) {
  if (!children) return null;
  return (
    <div className="markdown-view">
      <ReactMarkdown
        remarkPlugins={plugins}
        skipHtml={!allowImages}
        components={allowImages ? reportComponents : agentComponents}
      >{children}</ReactMarkdown>
    </div>
  );
});
