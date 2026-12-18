#!/usr/bin/env python3
"""Generate metadata.json from Git repository."""

import json
import os
import sys
from pathlib import Path
from datetime import datetime
import subprocess


def get_git_dates(file_path: Path) -> tuple:
    """Get creation and modification dates from Git.
    
    Args:
        file_path: Path to file
    
    Returns:
        Tuple of (created_at, updated_at) in ISO format
    """
    try:
        # 最初のコミット日
        created = subprocess.check_output(
            ['git', 'log', '--follow', '--format=%aI', '--reverse', str(file_path)],
            text=True,
            stderr=subprocess.DEVNULL
        ).strip().split('\n')[0]
        
        # 最後のコミット日
        updated = subprocess.check_output(
            ['git', 'log', '-1', '--format=%aI', str(file_path)],
            text=True,
            stderr=subprocess.DEVNULL
        ).strip()
        
        return created, updated
    except (subprocess.CalledProcessError, IndexError):
        # Gitが使えない場合はファイルのタイムスタンプを使用
        stat = file_path.stat()
        created = datetime.fromtimestamp(stat.st_ctime).isoformat()
        updated = datetime.fromtimestamp(stat.st_mtime).isoformat()
        return created, updated


def extract_tags_from_content(file_path: Path) -> list:
    """Extract tags from markdown frontmatter or content.
    
    Args:
        file_path: Path to markdown file
    
    Returns:
        List of tags
    """
    tags = []
    
    try:
        with open(file_path, 'r', encoding='utf-8') as f:
            content = f.read()
            
            # Frontmatter解析（簡易版）
            if content.startswith('---'):
                parts = content.split('---')
                if len(parts) >= 2:
                    frontmatter = parts[1]
                    for line in frontmatter.split('\n'):
                        if 'tags:' in line.lower():
                            # YAML配列形式: tags: [tag1, tag2]
                            if '[' in line:
                                tags_str = line.split('[')[1].split(']')[0]
                                tags = [t.strip().strip('"\'') for t in tags_str.split(',')]
                            # YAML改行形式: tags:\n  - tag1
                            else:
                                # 次の行から読み取り
                                continue
            
            # ディレクトリ名をタグとして追加
            if file_path.parent.name != 'docs':
                tags.append(file_path.parent.name)
    except Exception as e:
        print(f'Warning: Failed to extract tags from {file_path}: {e}', file=sys.stderr)
    
    return tags or ['general']


def extract_title(file_path: Path) -> str:
    """Extract title from markdown file.
    
    Args:
        file_path: Path to markdown file
    
    Returns:
        Document title
    """
    # デフォルト: ファイル名から生成
    title = file_path.stem.replace('-', ' ').replace('_', ' ').title()
    
    try:
        with open(file_path, 'r', encoding='utf-8') as f:
            # 最初のH1見出しを探す
            for line in f:
                line = line.strip()
                if line.startswith('# '):
                    title = line[2:].strip()
                    break
                # Frontmatterのtitleフィールド
                if line.startswith('title:'):
                    title = line.split(':', 1)[1].strip().strip('"\'')
                    break
    except Exception as e:
        print(f'Warning: Failed to extract title from {file_path}: {e}', file=sys.stderr)
    
    return title


def generate_metadata(docs_dir: str = './docs', output_file: str = None):
    """Generate metadata.json from markdown files.
    
    Args:
        docs_dir: Directory containing documentation files
        output_file: Output file path (default: docs_dir/metadata.json)
    """
    docs_path = Path(docs_dir).resolve()
    
    if not docs_path.exists():
        print(f'Error: Directory not found: {docs_path}', file=sys.stderr)
        sys.exit(1)
    
    metadata = []
    
    # すべてのMarkdownファイルを検索
    md_files = list(docs_path.rglob('*.md'))
    
    if not md_files:
        print(f'Warning: No markdown files found in {docs_path}', file=sys.stderr)
    
    for md_file in md_files:
        # 隠しファイルをスキップ
        if md_file.name.startswith('.'):
            continue
        
        relative_path = md_file.relative_to(docs_path)
        created, updated = get_git_dates(md_file)
        tags = extract_tags_from_content(md_file)
        title = extract_title(md_file)
        
        metadata.append({
            'url': str(relative_path).replace('\\', '/'),  # Windows対応
            'title': title,
            'tags': tags,
            'created_at': created,
            'updated_at': updated,
        })
    
    # ソート（URLでアルファベット順）
    metadata.sort(key=lambda x: x['url'])
    
    # 保存
    if output_file is None:
        output_file = docs_path / 'metadata.json'
    else:
        output_file = Path(output_file)
    
    with open(output_file, 'w', encoding='utf-8') as f:
        json.dump(metadata, f, ensure_ascii=False, indent=2)
    
    print(f'✓ Generated metadata for {len(metadata)} documents')
    print(f'✓ Output: {output_file}')


if __name__ == '__main__':
    import argparse
    
    parser = argparse.ArgumentParser(description='Generate metadata.json from documentation files')
    parser.add_argument(
        'docs_dir',
        nargs='?',
        default='./docs',
        help='Directory containing documentation files (default: ./docs)'
    )
    parser.add_argument(
        '-o', '--output',
        help='Output file path (default: <docs_dir>/metadata.json)'
    )
    
    args = parser.parse_args()
    
    generate_metadata(args.docs_dir, args.output)
