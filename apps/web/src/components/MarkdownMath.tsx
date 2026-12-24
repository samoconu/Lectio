import ReactMarkdown from "react-markdown";
import rehypeKatex from "rehype-katex";
import remarkGfm from "remark-gfm";
import remarkMath from "remark-math";
import "katex/dist/katex.min.css";

interface MarkdownMathProps {
  content: string;
  className?: string;
}

export function MarkdownMath({ content, className }: MarkdownMathProps) {
  return (
    <div className={className ? `md-content ${className}` : "md-content"}>
      <ReactMarkdown remarkPlugins={[remarkGfm, remarkMath]} rehypePlugins={[rehypeKatex]}>
        {content}
      </ReactMarkdown>
    </div>
  );
}
