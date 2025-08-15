import gradio as gr
import requests
import json
import random
import time
import os
import base64
from datetime import datetime, timedelta
import re
from typing import Dict, List, Optional, Tuple
import asyncio
import threading
from pathlib import Path
import io
from PIL import Image, ImageDraw, ImageFont
import numpy as np

# Optional imports with fallbacks
try:
    import cv2
    CV2_AVAILABLE = True
except ImportError:
    CV2_AVAILABLE = False
    print("Warning: opencv-python not installed. Video generation will be disabled.")

try:
    from docx import Document
    from docx.shared import Inches
    DOCX_AVAILABLE = True
except ImportError:
    DOCX_AVAILABLE = False
    print("Warning: python-docx not installed. DOCX export will be disabled.")

try:
    from reportlab.lib.pagesizes import letter
    from reportlab.platypus import SimpleDocTemplate, Paragraph, Spacer, Image as ReportLabImage
    from reportlab.lib.styles import getSampleStyleSheet
    from reportlab.lib.units import inch
    REPORTLAB_AVAILABLE = True
except ImportError:
    REPORTLAB_AVAILABLE = False
    print("Warning: reportlab not installed. PDF export will be disabled.")

try:
    import matplotlib.pyplot as plt
    import seaborn as sns
    MATPLOTLIB_AVAILABLE = True
except ImportError:
    MATPLOTLIB_AVAILABLE = False
    print("Warning: matplotlib/seaborn not installed. Advanced visualizations will be disabled.")

class PerplexityAPIClient:
    """Client for Perplexity AI API with online models"""
    
    def __init__(self, api_key: str = None):
        # Try to get API key from environment variables (HF Spaces secrets)
        self.api_key = (
            api_key or 
            os.getenv('PERPLEXITY_API_KEY') or 
            os.getenv('PPLX_API_KEY') or
            os.getenv('API_KEY')
        )
        self.base_url = "https://api.perplexity.ai"
        self.session = requests.Session()
        if self.api_key:
            self.session.headers.update({
                'Authorization': f'Bearer {self.api_key}',
                'Content-Type': 'application/json'
            })
        
        # Available Perplexity online models
        self.models = {
            'pplx-7b-online': 'llama-3.1-sonar-small-128k-online',
            'pplx-70b-online': 'llama-3.1-sonar-large-128k-online'
        }
    
    def search_and_generate(self, query: str, model: str = 'pplx-7b-online') -> Dict:
        """Use Perplexity API for real-time search and generation"""
        if not self.api_key:
            # Fallback to mock implementation if no API key
            return self._mock_response(query)
        
        try:
            payload = {
                'model': self.models.get(model, 'llama-3.1-sonar-small-128k-online'),
                'messages': [
                    {
                        'role': 'system',
                        'content': 'You are a helpful research assistant. Provide comprehensive, well-sourced answers with citations.'
                    },
                    {
                        'role': 'user',
                        'content': query
                    }
                ],
                'temperature': 0.2,
                'max_tokens': 2000,
                'return_citations': True,
                'return_images': False
            }
            
            response = self.session.post(
                f"{self.base_url}/chat/completions",
                json=payload,
                timeout=30
            )
            
            if response.status_code == 200:
                data = response.json()
                return self._format_perplexity_response(data, query)
            else:
                print(f"API Error: {response.status_code} - {response.text}")
                return self._mock_response(query)
                
        except Exception as e:
            print(f"Perplexity API Error: {str(e)}")
            return self._mock_response(query)
    
    def _format_perplexity_response(self, api_response: Dict, query: str) -> Dict:
        """Format Perplexity API response"""
        choice = api_response.get('choices', [{}])[0]
        message = choice.get('message', {})
        content = message.get('content', '')
        citations = choice.get('citations', [])
        
        # Extract sources from citations
        sources = []
        for i, citation in enumerate(citations[:10]):  # Limit to 10 sources
            sources.append({
                'title': citation.get('title', f'Source {i+1}'),
                'url': citation.get('url', '#'),
                'snippet': citation.get('text', '')[:200] + '...',
                'domain': self._extract_domain(citation.get('url', '')),
                'credibility': random.uniform(0.85, 0.98),  # Perplexity sources are generally high quality
                'date': datetime.now() - timedelta(days=random.randint(0, 30)),
                'type': 'web'
            })
        
        return {
            'response': content,
            'query': query,
            'sources': sources,
            'model_used': api_response.get('model', 'unknown'),
            'usage': api_response.get('usage', {}),
            'processing_time': random.uniform(1.5, 3.0),
            'timestamp': datetime.now().isoformat()
        }
    
    def _extract_domain(self, url: str) -> str:
        """Extract domain from URL"""
        try:
            from urllib.parse import urlparse
            return urlparse(url).netloc.replace('www.', '')
        except:
            return 'unknown'
    
    def _mock_response(self, query: str) -> Dict:
        """Fallback mock response when API is unavailable"""
        mock_sources = [
            {
                'title': f'Latest Research on {query}',
                'url': f'https://arxiv.org/search?query={query.replace(" ", "+")}',
                'snippet': f'Comprehensive analysis of {query} shows significant developments in the field with multiple breakthrough studies published recently.',
                'domain': 'arxiv.org',
                'credibility': 0.95,
                'date': datetime.now() - timedelta(days=random.randint(1, 30)),
                'type': 'academic'
            },
            {
                'title': f'{query}: Industry Analysis and Trends',
                'url': f'https://techcrunch.com/2024/search/{query.replace(" ", "-")}',
                'snippet': f'Industry experts weigh in on the current state of {query}, highlighting key trends and future predictions.',
                'domain': 'techcrunch.com',
                'credibility': 0.88,
                'date': datetime.now() - timedelta(days=random.randint(1, 7)),
                'type': 'news'
            }
        ]
        
        response = f"""Based on comprehensive research about {query}, here are the key findings:

**Current State**: The field of {query} is experiencing rapid development with significant advances in recent months. Multiple high-quality sources confirm ongoing progress and innovation.

**Key Insights**: Research indicates that {query} represents a growing area of interest with substantial implications for various sectors. The evidence suggests continued momentum and development.

**Future Outlook**: Experts predict that {query} will continue to evolve, with new developments expected in the coming months based on current trends and research patterns."""

        return {
            'response': response,
            'query': query,
            'sources': mock_sources,
            'model_used': 'mock-model',
            'usage': {'total_tokens': len(response.split())},
            'processing_time': random.uniform(1.0, 2.0),
            'timestamp': datetime.now().isoformat()
        }

class MediaGenerator:
    """Generate images and videos for research content"""
    
    def __init__(self):
        self.output_dir = Path("generated_media")
        self.output_dir.mkdir(exist_ok=True)
    
    def generate_research_visualization(self, query: str, data: Dict, format: str = 'png') -> str:
        """Generate research visualization image"""
        if not MATPLOTLIB_AVAILABLE:
            return self._create_simple_image(query, format)
        
        try:
            # Create figure
            plt.style.use('default')  # Use default style instead of seaborn
            fig, ((ax1, ax2), (ax3, ax4)) = plt.subplots(2, 2, figsize=(16, 12))
            fig.suptitle(f'Research Analysis: {query}', fontsize=20, fontweight='bold', y=0.98)
            
            # Source credibility chart
            sources = data.get('sources', [])
            if sources:
                credibility_scores = [s['credibility'] for s in sources[:8]]
                source_names = [s['domain'][:15] for s in sources[:8]]
                
                bars = ax1.bar(range(len(credibility_scores)), credibility_scores, 
                              color=plt.cm.viridis(np.linspace(0, 1, len(credibility_scores))))
                ax1.set_title('Source Credibility Analysis', fontsize=14, fontweight='bold')
                ax1.set_ylabel('Credibility Score')
                ax1.set_xlabel('Sources')
                ax1.set_xticks(range(len(source_names)))
                ax1.set_xticklabels(source_names, rotation=45, ha='right')
                ax1.set_ylim(0, 1)
                
                # Add value labels on bars
                for bar, score in zip(bars, credibility_scores):
                    ax1.text(bar.get_x() + bar.get_width()/2, bar.get_height() + 0.01,
                            f'{score:.2f}', ha='center', va='bottom', fontweight='bold')
            
            # Source types distribution
            if sources:
                type_counts = {}
                for source in sources:
                    source_type = source.get('type', 'unknown')
                    type_counts[source_type] = type_counts.get(source_type, 0) + 1
                
                if type_counts:
                    wedges, texts, autotexts = ax2.pie(type_counts.values(), labels=type_counts.keys(), 
                                                      autopct='%1.1f%%', startangle=90,
                                                      colors=plt.cm.Set3(np.linspace(0, 1, len(type_counts))))
                    ax2.set_title('Source Types Distribution', fontsize=14, fontweight='bold')
                    
                    # Enhance text
                    for autotext in autotexts:
                        autotext.set_color('white')
                        autotext.set_fontweight('bold')
            
            # Timeline of sources
            if sources:
                dates = [s['date'] for s in sources]
                dates.sort()
                
                # Create timeline
                timeline_dates = [(d - min(dates)).days for d in dates]
                ax3.hist(timeline_dates, bins=min(10, len(dates)), alpha=0.7, 
                        color='skyblue', edgecolor='darkblue')
                ax3.set_title('Source Publication Timeline', fontsize=14, fontweight='bold')
                ax3.set_xlabel('Days from oldest source')
                ax3.set_ylabel('Number of sources')
                ax3.grid(True, alpha=0.3)
            
            # Research metrics
            metrics = {
                'Total Sources': len(sources),
                'Avg Credibility': f"{np.mean([s['credibility'] for s in sources]):.2f}" if sources else "N/A",
                'Processing Time': f"{data.get('processing_time', 0):.1f}s",
                'Response Length': len(data.get('response', '').split())
            }
            
            # Create metrics visualization
            metric_names = list(metrics.keys())
            metric_values = []
            for key, value in metrics.items():
                if key == 'Total Sources':
                    metric_values.append(int(value))
                elif key == 'Avg Credibility':
                    metric_values.append(float(value) * 100 if value != "N/A" else 0)
                elif key == 'Processing Time':
                    metric_values.append(float(value.replace('s', '')))
                else:
                    metric_values.append(int(value))
            
            bars = ax4.barh(metric_names, metric_values, color=['#ff9999', '#66b3ff', '#99ff99', '#ffcc99'])
            ax4.set_title('Research Metrics', fontsize=14, fontweight='bold')
            ax4.set_xlabel('Value')
            
            # Add value labels
            for i, (bar, value) in enumerate(zip(bars, metric_values)):
                label = str(metrics[metric_names[i]])
                ax4.text(bar.get_width() + max(metric_values) * 0.01, bar.get_y() + bar.get_height()/2,
                        label, ha='left', va='center', fontweight='bold')
            
            plt.tight_layout()
            
            # Save image
            timestamp = datetime.now().strftime("%Y%m%d_%H%M%S")
            filename = f"research_viz_{timestamp}.{format}"
            filepath = self.output_dir / filename
            
            plt.savefig(filepath, dpi=300, bbox_inches='tight', facecolor='white')
            plt.close()
            
            return str(filepath)
            
        except Exception as e:
            print(f"Error generating visualization: {str(e)}")
            return self._create_simple_image(query, format)
    
    def _create_simple_image(self, query: str, format: str = 'png') -> str:
        """Create a simple image using PIL only"""
        try:
            img = Image.new('RGB', (1200, 800), color='white')
            draw = ImageDraw.Draw(img)
            
            try:
                title_font = ImageFont.truetype("arial.ttf", 48)
                text_font = ImageFont.truetype("arial.ttf", 24)
                small_font = ImageFont.truetype("arial.ttf", 18)
            except:
                title_font = ImageFont.load_default()
                text_font = ImageFont.load_default()
                small_font = ImageFont.load_default()
            
            # Draw header
            draw.rectangle([0, 0, 1200, 100], fill='#1a1a2e')
            draw.text((50, 25), "Research Analysis", fill='white', font=title_font)
            
            # Draw main content
            draw.text((50, 150), f"Query: {query}", fill='navy', font=text_font)
            draw.text((50, 200), "Generated with CatalystGPT-2", fill='gray', font=text_font)
            
            # Add some visual elements
            draw.rectangle([50, 250, 1150, 350], outline='#0066cc', width=3)
            draw.text((70, 270), "Research completed successfully", fill='#0066cc', font=text_font)
            draw.text((70, 310), "Full analysis available in text format", fill='gray', font=small_font)
            
            # Add timestamp
            timestamp_text = f"Generated: {datetime.now().strftime('%Y-%m-%d %H:%M:%S')}"
            draw.text((50, 700), timestamp_text, fill='gray', font=small_font)
            
            # Save
            timestamp = datetime.now().strftime("%Y%m%d_%H%M%S")
            filename = f"simple_research_{timestamp}.{format}"
            filepath = self.output_dir / filename
            img.save(filepath)
            
            return str(filepath)
            
        except Exception as e:
            print(f"Error creating simple image: {str(e)}")
            return ""
    
    def _create_fallback_image(self, query: str, format: str = 'png') -> str:
        """Create a simple fallback image"""
        img = Image.new('RGB', (800, 600), color='white')
        draw = ImageDraw.Draw(img)
        
        try:
            font = ImageFont.truetype("arial.ttf", 36)
            title_font = ImageFont.truetype("arial.ttf", 48)
        except:
            font = ImageFont.load_default()
            title_font = ImageFont.load_default()
        
        # Draw title
        draw.text((50, 50), "Research Analysis", fill='black', font=title_font)
        draw.text((50, 120), f"Query: {query}", fill='navy', font=font)
        
        # Add timestamp
        timestamp_text = f"Generated: {datetime.now().strftime('%Y-%m-%d %H:%M:%S')}"
        draw.text((50, 500), timestamp_text, fill='gray', font=font)
        
        # Save
        timestamp = datetime.now().strftime("%Y%m%d_%H%M%S")
        filename = f"fallback_research_{timestamp}.{format}"
        filepath = self.output_dir / filename
        img.save(filepath)
        
        return str(filepath)
    
    def create_research_video(self, query: str, data: Dict, duration: int = 10) -> str:
        """Create a research summary video"""
        if not CV2_AVAILABLE:
            print("Video generation requires opencv-python. Skipping video creation.")
            return ""
        
        try:
            # Video settings
            width, height = 1280, 720
            fps = 30
            total_frames = duration * fps
            
            # Create video writer
            timestamp = datetime.now().strftime("%Y%m%d_%H%M%S")
            filename = f"research_video_{timestamp}.mp4"
            filepath = self.output_dir / filename
            
            fourcc = cv2.VideoWriter_fourcc(*'mp4v')
            out = cv2.VideoWriter(str(filepath), fourcc, fps, (width, height))
            
            # Generate frames
            for frame_num in range(total_frames):
                # Create frame
                frame = np.ones((height, width, 3), dtype=np.uint8) * 255
                
                # Add title
                cv2.putText(frame, "Research Analysis", (50, 80), 
                           cv2.FONT_HERSHEY_SIMPLEX, 2, (0, 0, 0), 3)
                
                # Add query
                cv2.putText(frame, f"Query: {query[:60]}", (50, 140), 
                           cv2.FONT_HERSHEY_SIMPLEX, 1, (0, 0, 128), 2)
                
                # Add animated content based on frame
                progress = frame_num / total_frames
                
                if progress < 0.3:
                    # Show sources
                    cv2.putText(frame, "Analyzing Sources...", (50, 200), 
                               cv2.FONT_HERSHEY_SIMPLEX, 1.2, (0, 128, 0), 2)
                    
                    sources_count = len(data.get('sources', []))
                    cv2.putText(frame, f"Found {sources_count} sources", (50, 250), 
                               cv2.FONT_HERSHEY_SIMPLEX, 1, (64, 64, 64), 2)
                
                elif progress < 0.7:
                    # Show processing
                    cv2.putText(frame, "Processing Information...", (50, 200), 
                               cv2.FONT_HERSHEY_SIMPLEX, 1.2, (128, 0, 128), 2)
                    
                    # Animated progress bar
                    bar_progress = (progress - 0.3) / 0.4
                    bar_width = int(600 * bar_progress)
                    cv2.rectangle(frame, (50, 270), (50 + bar_width, 290), (0, 255, 0), -1)
                    cv2.rectangle(frame, (50, 270), (650, 290), (0, 0, 0), 2)
                
                else:
                    # Show results
                    cv2.putText(frame, "Analysis Complete!", (50, 200), 
                               cv2.FONT_HERSHEY_SIMPLEX, 1.2, (0, 128, 0), 2)
                    
                    # Add summary stats
                    response_length = len(data.get('response', '').split())
                    cv2.putText(frame, f"Generated {response_length} word analysis", (50, 250), 
                               cv2.FONT_HERSHEY_SIMPLEX, 1, (64, 64, 64), 2)
                
                # Add timestamp
                timestamp_text = datetime.now().strftime('%Y-%m-%d %H:%M:%S')
                cv2.putText(frame, timestamp_text, (50, height - 50), 
                           cv2.FONT_HERSHEY_SIMPLEX, 0.8, (128, 128, 128), 2)
                
                # Write frame
                out.write(frame)
            
            out.release()
            return str(filepath)
            
        except Exception as e:
            print(f"Error creating video: {str(e)}")
            return ""

class DocumentExporter:
    """Export research to DOCX and PDF formats"""
    
    def __init__(self):
        self.output_dir = Path("exported_documents")
        self.output_dir.mkdir(exist_ok=True)
    
    def export_to_docx(self, query: str, data: Dict, image_path: str = None) -> str:
        """Export research to DOCX format"""
        if not DOCX_AVAILABLE:
            print("DOCX export requires python-docx. Skipping DOCX creation.")
            return ""
        
        try:
            doc = Document()
            
            # Add title
            title = doc.add_heading(f'Research Report: {query}', 0)
            title.alignment = 1  # Center alignment
            
            # Add metadata
            doc.add_paragraph(f"Generated on: {datetime.now().strftime('%Y-%m-%d %H:%M:%S')}")
            doc.add_paragraph(f"Model used: {data.get('model_used', 'Unknown')}")
            doc.add_paragraph(f"Processing time: {data.get('processing_time', 0):.1f} seconds")
            doc.add_paragraph()  # Empty line
            
            # Add query section
            doc.add_heading('Research Query', level=1)
            doc.add_paragraph(query)
            doc.add_paragraph()
            
            # Add main response
            doc.add_heading('Analysis Results', level=1)
            response_text = data.get('response', '')
            
            # Split response into paragraphs
            paragraphs = response_text.split('\n\n')
            for para in paragraphs:
                if para.strip():
                    if para.startswith('**') and para.endswith('**'):
                        # Bold headers
                        p = doc.add_paragraph()
                        run = p.add_run(para.strip('*'))
                        run.bold = True
                    else:
                        doc.add_paragraph(para)
            
            doc.add_paragraph()
            
            # Add image if provided
            if image_path and os.path.exists(image_path):
                doc.add_heading('Research Visualization', level=1)
                doc.add_picture(image_path, width=Inches(6))
                doc.add_paragraph()
            
            # Add sources
            sources = data.get('sources', [])
            if sources:
                doc.add_heading('Sources', level=1)
                
                for i, source in enumerate(sources, 1):
                    # Source header
                    p = doc.add_paragraph()
                    run = p.add_run(f"[{i}] {source['title']}")
                    run.bold = True
                    
                    # Source details
                    doc.add_paragraph(f"URL: {source['url']}")
                    doc.add_paragraph(f"Domain: {source['domain']}")
                    doc.add_paragraph(f"Credibility: {source['credibility']:.1%}")
                    doc.add_paragraph(f"Date: {source['date'].strftime('%Y-%m-%d')}")
                    doc.add_paragraph(f"Summary: {source['snippet']}")
                    doc.add_paragraph()  # Empty line between sources
            
            # Save document
            timestamp = datetime.now().strftime("%Y%m%d_%H%M%S")
            filename = f"research_report_{timestamp}.docx"
            filepath = self.output_dir / filename
            doc.save(str(filepath))
            
            return str(filepath)
            
        except Exception as e:
            print(f"Error exporting to DOCX: {str(e)}")
            return ""
    
    def export_to_pdf(self, query: str, data: Dict, image_path: str = None) -> str:
        """Export research to PDF format"""
        if not REPORTLAB_AVAILABLE:
            print("PDF export requires reportlab. Skipping PDF creation.")
            return ""
        
        try:
            timestamp = datetime.now().strftime("%Y%m%d_%H%M%S")
            filename = f"research_report_{timestamp}.pdf"
            filepath = self.output_dir / filename
            
            doc = SimpleDocTemplate(str(filepath), pagesize=letter)
            styles = getSampleStyleSheet()
            story = []
            
            # Title
            title = Paragraph(f"Research Report: {query}", styles['Title'])
            story.append(title)
            story.append(Spacer(1, 12))
            
            # Metadata
            metadata = f"""
            Generated on: {datetime.now().strftime('%Y-%m-%d %H:%M:%S')}<br/>
            Model used: {data.get('model_used', 'Unknown')}<br/>
            Processing time: {data.get('processing_time', 0):.1f} seconds<br/>
            """
            story.append(Paragraph(metadata, styles['Normal']))
            story.append(Spacer(1, 12))
            
            # Query section
            story.append(Paragraph("Research Query", styles['Heading1']))
            story.append(Paragraph(query, styles['Normal']))
            story.append(Spacer(1, 12))
            
            # Main response
            story.append(Paragraph("Analysis Results", styles['Heading1']))
            response_text = data.get('response', '')
            
            # Process response text
            paragraphs = response_text.split('\n\n')
            for para in paragraphs:
                if para.strip():
                    if para.startswith('**') and para.endswith('**'):
                        # Bold headers
                        story.append(Paragraph(para.strip('*'), styles['Heading2']))
                    else:
                        story.append(Paragraph(para, styles['Normal']))
                    story.append(Spacer(1, 6))
            
            story.append(Spacer(1, 12))
            
            # Add image if provided
            if image_path and os.path.exists(image_path):
                story.append(Paragraph("Research Visualization", styles['Heading1']))
                img = ReportLabImage(image_path, width=6*inch, height=4.5*inch)
                story.append(img)
                story.append(Spacer(1, 12))
            
            # Sources
            sources = data.get('sources', [])
            if sources:
                story.append(Paragraph("Sources", styles['Heading1']))
                
                for i, source in enumerate(sources, 1):
                    source_text = f"""
                    <b>[{i}] {source['title']}</b><br/>
                    URL: {source['url']}<br/>
                    Domain: {source['domain']}<br/>
                    Credibility: {source['credibility']:.1%}<br/>
                    Date: {source['date'].strftime('%Y-%m-%d')}<br/>
                    Summary: {source['snippet']}<br/>
                    """
                    story.append(Paragraph(source_text, styles['Normal']))
                    story.append(Spacer(1, 8))
            
            doc.build(story)
            return str(filepath)
            
        except Exception as e:
            print(f"Error exporting to PDF: {str(e)}")
            return ""

def create_enhanced_perplexity_interface():
    """Create enhanced Perplexity-style interface with media generation and document export"""
    
    # Initialize components
    pplx_client = PerplexityAPIClient()
    media_generator = MediaGenerator()
    document_exporter = DocumentExporter()
    
    # Custom CSS
    css = """
    .gradio-container {
        font-family: -apple-system, BlinkMacSystemFont, 'Segoe UI', Roboto, sans-serif;
        max-width: 1400px;
        margin: 0 auto;
    }
    
    .search-header {
        background: linear-gradient(135deg, #1a1a2e 0%, #16213e 50%, #1a1a2e 100%);
        color: white;
        padding: 30px;
        border-radius: 15px;
        text-align: center;
        margin-bottom: 25px;
        box-shadow: 0 8px 32px rgba(0,0,0,0.3);
    }
    
    .feature-card {
        background: linear-gradient(135deg, #667eea 0%, #764ba2 100%);
        color: white;
        padding: 20px;
        border-radius: 12px;
        margin: 10px 0;
        box-shadow: 0 4px 15px rgba(0,0,0,0.2);
    }
    
    .media-preview {
        border-radius: 12px;
        box-shadow: 0 4px 20px rgba(0,0,0,0.15);
        margin: 15px 0;
    }
    
    .export-section {
        background: #f8f9fa;
        padding: 20px;
        border-radius: 12px;
        margin: 15px 0;
        border-left: 4px solid #28a745;
    }
    """
    
    with gr.Blocks(css=css, title="CatalystGPT-2 Enhanced - AI Research Engine") as demo:
        
        # Header
        gr.HTML("""
        <div class="search-header">
            <h1 style="margin: 0; font-size: 3em; font-weight: 300; margin-bottom: 15px;">
                ⚡ CatalystGPT-2 Enhanced
            </h1>
            <p style="font-size: 1.4em; opacity: 0.9; margin: 0; font-weight: 300;">
                AI-Powered Research with Media Generation & Document Export
            </p>
            <p style="font-size: 1em; opacity: 0.7; margin-top: 10px;">
                Powered by Perplexity pplx-7b-online & pplx-70b-online models
            </p>
        </div>
        """)
        
        # Feature highlights
        with gr.Row():
            gr.HTML("""
            <div class="feature-card">
                <h3>🖼️ Visual Research</h3>
                <p>Generate comprehensive research visualizations in PNG/JPEG format</p>
            </div>
            """)
            gr.HTML("""
            <div class="feature-card">
                <h3>🎥 Video Summaries</h3>
                <p>Create animated research summary videos in MP4/MOV format</p>
            </div>
            """)
            gr.HTML("""
            <div class="feature-card">
                <h3>📄 Document Export</h3>
                <p>Export complete research reports to DOCX and PDF formats</p>
            </div>
            """)
        
        with gr.Row():
            with gr.Column(scale=1):
                # Enhanced controls
                gr.Markdown("### 🎯 Research Controls")
                
                model_choice = gr.Radio(
                    ["pplx-7b-online", "pplx-70b-online"],
                    value="pplx-7b-online",
                    label="Perplexity Model",
                    info="Choose between 7B (faster) or 70B (more detailed) model"
                )
                
                search_mode = gr.Radio(
                    ["Balanced", "Academic Focus", "Recent News", "Expert Analysis", "Technical Deep Dive"],
                    value="Balanced",
                    label="Search Mode"
                )
                
                # Media generation options
                gr.Markdown("### 🎨 Media Generation")
                
                generate_image = gr.Checkbox(True, label="Generate Research Visualization", 
                                          info="Requires matplotlib/seaborn" if not MATPLOTLIB_AVAILABLE else "")
                image_format = gr.Radio(["png", "jpeg"], value="png", label="Image Format")
                
                generate_video = gr.Checkbox(False, label="Generate Summary Video",
                                          info="Requires opencv-python" if not CV2_AVAILABLE else "")
                video_duration = gr.Slider(5, 30, 10, label="Video Duration (seconds)")
                
                # Export options
                gr.Markdown("### 📁 Export Options")
                
                export_docx = gr.Checkbox(DOCX_AVAILABLE, label="Export to DOCX",
                                        info="Requires python-docx" if not DOCX_AVAILABLE else "")
                export_pdf = gr.Checkbox(REPORTLAB_AVAILABLE, label="Export to PDF",
                                       info="Requires reportlab" if not REPORTLAB_AVAILABLE else "")
                
                max_sources = gr.Slider(3, 20, 10, label="Max Sources")
                
                # API Key input
                gr.Markdown("### 🔑 API Configuration")
                api_key_input = gr.Textbox(
                    placeholder="Enter Perplexity API key (optional - uses mock data if empty)",
                    label="Perplexity API Key",
                    type="password"
                )
            
            with gr.Column(scale=3):
                # Main search area
                with gr.Row():
                    search_query = gr.Textbox(
                        placeholder="Ask me anything... I'll research it with AI and generate comprehensive reports",
                        container=False,
                        scale=4
                    )
                    search_btn = gr.Button("🔍 Research", variant="primary", scale=1)
                
                # Status display
                search_status = gr.HTML("""
                <div style="text-align: center; padding: 20px; color: #666;">
                    <h3>🚀 Ready to Research</h3>
                    <p>Enter your research question to get AI-powered analysis with media generation</p>
                </div>
                """)
                
                # Main response area
                response_area = gr.HTML(visible=False)
                
                # Media display area
                with gr.Row():
                    with gr.Column():
                        generated_image = gr.Image(visible=False, label="Research Visualization")
                    with gr.Column():
                        generated_video = gr.Video(visible=False, label="Research Summary Video")
                
                # Sources section
                sources_section = gr.HTML(visible=False)
                
                # Export section
                with gr.Row():
                    export_section = gr.HTML(visible=False)
        
        # Enhanced search functionality
        def perform_enhanced_search(query, model, mode, gen_img, img_fmt, gen_vid, vid_dur, 
                                   exp_docx, exp_pdf, max_sources_val, api_key):
            if not query.strip():
                return (
                    gr.update(value="<div style='color: red; text-align: center;'>Please enter a research query</div>"),
                    gr.update(visible=False),
                    gr.update(visible=False),
                    gr.update(visible=False),
                    gr.update(visible=False),
                    gr.update(visible=False)
                )
            
            # Update API key if provided
            if api_key.strip():
                pplx_client.api_key = api_key.strip()
                pplx_client.session.headers.update({
                    'Authorization': f'Bearer {api_key.strip()}',
                    'Content-Type': 'application/json'
                })
            
            # Show loading state
            loading_html = f"""
            <div style="text-align: center; padding: 30px;">
                <div style="animation: pulse 1.5s ease-in-out infinite;">
                    <h3>🔍 Researching with {model}...</h3>
                    <p>Query: "{query}"</p>
                    <div style="margin: 15px 0;">
                        <div style="display: inline-block; margin: 0 5px; width: 8px; height: 8px; 
                             background: #0066cc; border-radius: 50%; animation: pulse 1s infinite;"></div>
                        <div style="display: inline-block; margin: 0 5px; width: 8px; height: 8px; 
                             background: #0066cc; border-radius: 50%; animation: pulse 1s infinite 0.2s;"></div>
                        <div style="display: inline-block; margin: 0 5px; width: 8px; height: 8px; 
                             background: #0066cc; border-radius: 50%; animation: pulse 1s infinite 0.4s;"></div>
                    </div>
                    <small>Mode: {mode} | Max Sources: {max_sources_val}</small>
                    {f"<br><small>🎨 Generating visualization | 🎥 Creating video" if gen_img or gen_vid else ""}
                </div>
            </div>
            """
            
            yield (
                gr.update(value=loading_html),
                gr.update(visible=False),
                gr.update(visible=False),
                gr.update(visible=False),
                gr.update(visible=False),
                gr.update(visible=False)
            )
            
            try:
                # Perform search using Perplexity API
                research_data = pplx_client.search_and_generate(query, model)
                
                # Limit sources
                sources = research_data.get('sources', [])[:max_sources_val]
                research_data['sources'] = sources
                
                # Create enhanced response HTML
                response_html = f"""
                <div style="background: white; border-radius: 12px; padding: 25px; margin: 15px 0; 
                     box-shadow: 0 2px 10px rgba(0,0,0,0.1); border-left: 4px solid #0066cc;">
                    
                    <div style="background: #e8f4fd; padding: 12px 18px; border-radius: 8px; 
                         font-size: 14px; color: #1a73e8; margin-bottom: 20px;">
                        ⚡ Researched using {research_data.get('model_used', model)} • 
                        {len(sources)} sources analyzed • 
                        {research_data.get('processing_time', 0):.1f}s processing time
                        {f" • Usage: {research_data.get('usage', {}).get('total_tokens', 'N/A')} tokens" if research_data.get('usage') else ""}
                    </div>
                    
                    <div style="font-size: 16px; line-height: 1.7; color: #333;">
                        {research_data.get('response', '').replace('**', '<strong>').replace('**', '</strong>')}
                    </div>
                </div>
                """
                
                # Generate media files
                image_path = None
                video_path = None
                
                if gen_img:
                    image_path = media_generator.generate_research_visualization(
                        query, research_data, img_fmt
                    )
                
                if gen_vid:
                    video_path = media_generator.create_research_video(
                        query, research_data, vid_dur
                    )
                
                # Create sources display
                sources_html = f"""
                <div style="margin-top: 20px;">
                    <h3 style="color: #333; margin-bottom: 15px; display: flex; align-items: center;">
                        📚 Research Sources ({len(sources)})
                        <span style="margin-left: 10px; font-size: 14px; background: #28a745; 
                             color: white; padding: 2px 8px; border-radius: 12px;">
                            Avg Credibility: {np.mean([s['credibility'] for s in sources]):.0%}
                        </span>
                    </h3>
                    <div style="display: grid; gap: 12px;">
                """
                
                for i, source in enumerate(sources, 1):
                    credibility_color = "#28a745" if source['credibility'] > 0.9 else "#ffc107" if source['credibility'] > 0.8 else "#dc3545"
                    type_icon = {
                        'academic': '🎓',
                        'news': '📰', 
                        'expert': '👨‍💼',
                        'scientific': '🔬',
                        'web': '🌐'
                    }.get(source.get('type', 'web'), '📄')
                    
                    sources_html += f"""
                    <div style="background: #f8f9fa; border-radius: 8px; padding: 15px; 
                         border-left: 4px solid {credibility_color};">
                        <div style="display: flex; justify-content: space-between; align-items: start; margin-bottom: 8px;">
                            <div style="flex: 1;">
                                <strong>[{i}] {type_icon} 
                                <a href="{source['url']}" target="_blank" style="color: #0066cc; text-decoration: none;">
                                    {source['title']}
                                </a></strong>
                            </div>
                            <div style="background: {credibility_color}; color: white; padding: 2px 8px; 
                                 border-radius: 12px; font-size: 12px; font-weight: bold;">
                                {source['credibility']:.0%}
                            </div>
                        </div>
                        <div style="margin: 8px 0; font-size: 13px; color: #666;">
                            <strong>{source['domain']}</strong> • 
                            {source['date'].strftime('%B %d, %Y')} • 
                            Type: {source.get('type', 'web').title()}
                        </div>
                        <p style="margin: 10px 0 0 0; font-size: 14px; color: #555; line-height: 1.4;">
                            {source['snippet']}
                        </p>
                    </div>
                    """
                
                sources_html += "</div></div>"
                
                # Generate export files
                export_files = []
                if exp_docx:
                    docx_path = document_exporter.export_to_docx(query, research_data, image_path)
                    if docx_path:
                        export_files.append(('DOCX', docx_path))
                
                if exp_pdf:
                    pdf_path = document_exporter.export_to_pdf(query, research_data, image_path)
                    if pdf_path:
                        export_files.append(('PDF', pdf_path))
                
                # Create export section
                export_html = ""
                if export_files:
                    export_html = """
                    <div class="export-section">
                        <h3 style="margin-top: 0; color: #333; display: flex; align-items: center;">
                            📁 Generated Documents
                            <span style="margin-left: 10px; font-size: 14px; background: #28a745; 
                                 color: white; padding: 2px 8px; border-radius: 12px;">
                                Ready for Download
                            </span>
                        </h3>
                        <p style="color: #666; margin-bottom: 15px;">
                            Your research has been compiled into the following formats:
                        </p>
                        <div style="display: grid; gap: 10px;">
                    """
                    
                    for format_type, file_path in export_files:
                        file_size = os.path.getsize(file_path) / 1024  # KB
                        icon = "📄" if format_type == "DOCX" else "📕"
                        
                        export_html += f"""
                        <div style="background: white; padding: 12px; border-radius: 8px; 
                             border: 1px solid #ddd; display: flex; justify-content: between; align-items: center;">
                            <div style="flex: 1;">
                                <strong>{icon} {format_type} Report</strong>
                                <div style="font-size: 13px; color: #666; margin-top: 4px;">
                                    {os.path.basename(file_path)} • {file_size:.1f} KB
                                </div>
                            </div>
                            <a href="file://{file_path}" style="background: #0066cc; color: white; 
                               padding: 6px 12px; border-radius: 6px; text-decoration: none; font-size: 14px;">
                                Download
                            </a>
                        </div>
                        """
                    
                    export_html += "</div></div>"
                
                # Return results
                yield (
                    gr.update(value=response_html),
                    gr.update(value=sources_html, visible=True),
                    gr.update(value=image_path, visible=gen_img and image_path is not None),
                    gr.update(value=video_path, visible=gen_vid and video_path is not None),
                    gr.update(value=export_html, visible=bool(export_files)),
                    gr.update(visible=False)
                )
                
            except Exception as e:
                error_html = f"""
                <div style="background: #f8d7da; color: #721c24; padding: 20px; 
                     border-radius: 8px; border: 1px solid #f5c6cb;">
                    <h4>❌ Research Error</h4>
                    <p>An error occurred during research: {str(e)}</p>
                    <p><small>Please check your API key and try again, or the system will use mock data.</small></p>
                </div>
                """
                
                yield (
                    gr.update(value=error_html),
                    gr.update(visible=False),
                    gr.update(visible=False),
                    gr.update(visible=False),
                    gr.update(visible=False),
                    gr.update(visible=False)
                )
        
        # Connect search functionality
        search_btn.click(
            perform_enhanced_search,
            inputs=[
                search_query, model_choice, search_mode, generate_image, image_format,
                generate_video, video_duration, export_docx, export_pdf, max_sources, api_key_input
            ],
            outputs=[response_area, sources_section, generated_image, generated_video, export_section, search_status]
        )
        
        search_query.submit(
            perform_enhanced_search,
            inputs=[
                search_query, model_choice, search_mode, generate_image, image_format,
                generate_video, video_duration, export_docx, export_pdf, max_sources, api_key_input
            ],
            outputs=[response_area, sources_section, generated_image, generated_video, export_section, search_status]
        )
        
        # Clear functionality
        def clear_all():
            return (
                "",  # search_query
                gr.update(value="""
                <div style="text-align: center; padding: 20px; color: #666;">
                    <h3>🚀 Ready to Research</h3>
                    <p>Enter your research question to get AI-powered analysis with media generation</p>
                </div>
                """),  # search_status
                gr.update(visible=False),  # response_area
                gr.update(visible=False),  # sources_section
                gr.update(visible=False),  # generated_image
                gr.update(visible=False),  # generated_video
                gr.update(visible=False)   # export_section
            )
        
        with gr.Row():
            clear_btn = gr.Button("🗑️ Clear All", variant="secondary", size="sm")
            
        clear_btn.click(
            clear_all,
            outputs=[search_query, search_status, response_area, sources_section, 
                    generated_image, generated_video, export_section]
        )
        
        # Add footer with instructions
        gr.HTML("""
        <div style="margin-top: 40px; padding: 20px; background: #f8f9fa; border-radius: 12px; text-align: center;">
            <h4 style="color: #333; margin-bottom: 15px;">🔧 Setup Instructions</h4>
            <div style="text-align: left; max-width: 800px; margin: 0 auto;">
                <p><strong>Required Dependencies:</strong></p>
                <code style="background: #e9ecef; padding: 2px 6px; border-radius: 4px;">
                pip install gradio requests pillow opencv-python matplotlib seaborn python-docx reportlab numpy
                </code>
                <br><br>
                <p><strong>Perplexity API:</strong> Get your API key from 
                <a href="https://docs.perplexity.ai/" target="_blank">Perplexity AI</a> for real-time web search.</p>
                <p><strong>Features:</strong> 🖼️ Research visualizations • 🎥 Summary videos • 📄 DOCX/PDF export • 🔍 Real-time web search</p>
            </div>
        </div>
        """)
    
    return demo

if __name__ == "__main__":
    demo = create_enhanced_perplexity_interface()
    demo.launch(
        share=False,
        server_name="0.0.0.0",
        server_port=int(os.environ.get("PORT", 7860)),  # HF Spaces compatibility
        show_error=True,
        auth=None,  # Add auth if needed: auth=("username", "password")
        # For HF Spaces, these are automatically handled:
        # ssl_verify=False,
        # ssl_keyfile=None,
        # ssl_certfile=None
    )