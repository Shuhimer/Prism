import {memo} from 'react';
import ReactMarkdown from 'react-markdown';
const components={img:()=>null};
/** Keep unchanged messages out of Markdown parsing while the composer updates. */
export const AgentMarkdown=memo(function AgentMarkdown({children}:{children:string}) {
  return <ReactMarkdown skipHtml components={components}>{children}</ReactMarkdown>;
});
