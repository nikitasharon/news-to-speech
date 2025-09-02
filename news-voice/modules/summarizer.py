# modules/summarizer.py - AI-based News Summarization Module
"""
News Summarizer Module
======================

Handles AI-based summarization of news articles using pre-trained models.
Supports multiple summarization backends including Hugging Face transformers.

Features:
- BART, T5, Pegasus model support
- Configurable summary length
- Batch processing capability
- Fallback summarization methods
"""

import logging
import asyncio
from typing import List, Dict, Optional, Union
import torch
from transformers import (
    AutoTokenizer, AutoModelForSeq2SeqLM, 
    pipeline, Pipeline
)
import re
import nltk
from nltk.tokenize import sent_tokenize
import threading
from functools import lru_cache

# Download required NLTK data
try:
    nltk.data.find('tokenizers/punkt')
except LookupError:
    nltk.download('punkt', quiet=True)

logger = logging.getLogger(__name__)

class NewsSummarizer:
    """
    AI-powered news article summarizer using transformer models
    """
    
    def __init__(self, config: Dict):
        """
        Initialize summarizer with configuration
        
        Args:
            config: Summarization configuration dictionary
        """
        self.config = config
        self.model_name = config.get('model_name', 'facebook/bart-large-cnn')
        self.max_length = config.get('max_length', 150)
        self.min_length = config.get('min_length', 50)
        self.device = config.get('device', 'cuda' if torch.cuda.is_available() else 'cpu')
        
        self.model = None
        self.tokenizer = None
        self.pipeline = None
        self._model_lock = threading.Lock()
        
        logger.info(f"Initialized NewsSummarizer with model: {self.model_name}")
        logger.info(f"Using device: {self.device}")
        
        # Initialize model in background
        asyncio.create_task(self._initialize_model())
    
    async def _initialize_model(self):
        """Initialize the summarization model and tokenizer"""
        try:
            logger.info(f"Loading summarization model: {self.model_name}")
            
            with self._model_lock:
                # Load tokenizer and model
                self.tokenizer = AutoTokenizer.from_pretrained(self.model_name)
                self.model = AutoModelForSeq2SeqLM.from_pretrained(self.model_name)
                
                # Move to appropriate device
                if self.device == 'cuda' and torch.cuda.is_available():
                    self.model = self.model.to('cuda')
                
                # Create pipeline for easier inference
                self.pipeline = pipeline(
                    "summarization",
                    model=self.model,
                    tokenizer=self.tokenizer,
                    device=0 if self.device == 'cuda' else -1
                )
            
            logger.info("Summarization model loaded successfully")
            
        except Exception as e:
            logger.error(f"Failed to load summarization model: {e}")
            logger.info("Will use fallback extractive summarization")
    
    def _preprocess_text(self, text: str) -> str:
        """
        Preprocess text before summarization
        
        Args:
            text: Raw article text
            
        Returns:
            Cleaned and preprocessed text
        """
        # Remove extra whitespace and newlines
        text = re.sub(r'\s+', ' ', text).strip()
        
        # Remove URLs
        text = re.sub(r'http[s]?://(?:[a-zA-Z]|[0-9]|[$-_@.&+]|[!*\\(\\),]|(?:%[0-9a-fA-F][0-9a-fA-F]))+', '', text)
        
        # Remove email addresses
        text = re.sub(r'\S+@\S+', '', text)
        
        # Clean up multiple spaces
        text = re.sub(r'\s+', ' ', text).strip()
        
        return text
    
    def _split_long_text(self, text: str, max_tokens: int = 1000) -> List[str]:
        """
        Split long text into chunks for processing
        
        Args:
            text: Input text
            max_tokens: Maximum tokens per chunk
            
        Returns:
            List of text chunks
        """
        if not self.tokenizer:
            # Fallback: split by sentences
            sentences = sent_tokenize(text)
            chunks = []
            current_chunk = ""
            
            for sentence in sentences:
                if len(current_chunk.split()) + len(sentence.split()) <= max_tokens:
                    current_chunk += " " + sentence
                else:
                    if current_chunk:
                        chunks.append(current_chunk.strip())
                    current_chunk = sentence
            
            if current_chunk:
                chunks.append(current_chunk.strip())
            
            return chunks
        
        # Use tokenizer to split accurately
        tokens = self.tokenizer.tokenize(text)
        chunks = []
        
        for i in range(0, len(tokens), max_tokens):
            chunk_tokens = tokens[i:i + max_tokens]
            chunk_text = self.tokenizer.convert_tokens_to_string(chunk_tokens)
            chunks.append(chunk_text)
        
        return chunks
    
    async def summarize(self, text: str) -> str:
        """
        Summarize a news article
        
        Args:
            text: Article text to summarize
            
        Returns:
            Generated summary
        """
        try:
            # Preprocess text
            cleaned_text = self._preprocess_text(text)
            
            if len(cleaned_text.split()) < 50:
                logger.warning("Text too short for meaningful summarization")
                return self._extractive_summary(cleaned_text)
            
            # Check if model is available
            if self.pipeline is None:
                logger.info("AI model not available, using extractive summarization")
                return self._extractive_summary(cleaned_text)
            
            # Generate summary using AI model
            return await self._ai_summarize(cleaned_text)
            
        except Exception as e:
            logger.error(f"Error in summarization: {e}")
            # Fallback to extractive summarization
            return self._extractive_summary(text)
    
    async def _ai_summarize(self, text: str) -> str:
        """
        Generate summary using AI model
        
        Args:
            text: Preprocessed text
            
        Returns:
            AI-generated summary
        """
        try:
            # Handle long text by splitting
            if len(text.split()) > 1000:
                chunks = self._split_long_text(text, 900)
                chunk_summaries = []
                
                for chunk in chunks:
                    chunk_summary = await self._summarize_chunk(chunk)
                    if chunk_summary:
                        chunk_summaries.append(chunk_summary)
                
                # Combine chunk summaries and summarize again if needed
                combined_text = " ".join(chunk_summaries)
                if len(combined_text.split()) > self.max_length * 2:
                    final_summary = await self._summarize_chunk(combined_text)
                    return final_summary or combined_text
                else:
                    return combined_text
            else:
                return await self._summarize_chunk(text)
            
        except Exception as e:
            logger.error(f"AI summarization failed: {e}")
            return self._extractive_summary(text)
    
    async def _summarize_chunk(self, text: str) -> Optional[str]:
        """
        Summarize a single chunk of text
        
        Args:
            text: Text chunk to summarize
            
        Returns:
            Summary or None if failed
        """
        try:
            # Run in thread to avoid blocking
            loop = asyncio.get_event_loop()
            
            def _generate():
                with self._model_lock:
                    result = self.pipeline(
                        text,
                        max_length=self.max_length,
                        min_length=self.min_length,
                        do_sample=False,
                        truncation=True
                    )
                return result[0]['summary_text']
            
            summary = await loop.run_in_executor(None, _generate)
            return summary.strip()
            
        except Exception as e:
            logger.error(f"Chunk summarization failed: {e}")
            return None
    
    def _extractive_summary(self, text: str) -> str:
        """
        Fallback extractive summarization using sentence scoring
        
        Args:
            text: Input text
            
        Returns:
            Extractive summary
        """
        try:
            sentences = sent_tokenize(text)
            
            if len(sentences) <= 3:
                return text
            
            # Simple sentence scoring based on word frequency
            word_freq = {}
            words = text.lower().split()
            
            # Calculate word frequencies
            for word in words:
                word = re.sub(r'[^a-zA-Z0-9]', '', word)
                if len(word) > 3:  # Ignore short words
                    word_freq[word] = word_freq.get(word, 0) + 1
            
            # Score sentences
            sentence_scores = {}
            for sentence in sentences:
                score = 0
                words_in_sentence = sentence.lower().split()
                
                for word in words_in_sentence:
                    word = re.sub(r'[^a-zA-Z0-9]', '', word)
                    if word in word_freq:
                        score += word_freq[word]
                
                sentence_scores[sentence] = score
            
            # Select top sentences
            num_sentences = max(2, min(5, len(sentences) // 3))
            top_sentences = sorted(sentence_scores.items(), key=lambda x: x[1], reverse=True)[:num_sentences]
            
            # Sort by original order
            summary_sentences = []
            for sentence in sentences:
                if any(sentence == s[0] for s in top_sentences):
                    summary_sentences.append(sentence)
            
            summary = " ".join(summary_sentences)
            
            # Truncate if too long
            words = summary.split()
            if len(words) > self.max_length:
                summary = " ".join(words[:self.max_length]) + "..."
            
            return summary
            
        except Exception as e:
            logger.error(f"Extractive summarization failed: {e}")
            # Ultimate fallback: first few sentences
            sentences = sent_tokenize(text)
            return " ".join(sentences[:2])
    
    async def summarize_batch(self, texts: List[str]) -> List[str]:
        """
        Summarize multiple texts in batch
        
        Args:
            texts: List of texts to summarize
            
        Returns:
            List of summaries
        """
        logger.info(f"Batch summarizing {len(texts)} texts")
        
        summaries = []
        for i, text in enumerate(texts):
            try:
                summary = await self.summarize(text)
                summaries.append(summary)
                logger.info(f"Summarized text {i+1}/{len(texts)}")
            except Exception as e:
                logger.error(f"Failed to summarize text {i+1}: {e}")
                summaries.append(self._extractive_summary(text))
        
        return summaries
    
    def get_model_info(self) -> Dict:
        """
        Get information about the loaded model
        
        Returns:
            Model information dictionary
        """
        return {
            'model_name': self.model_name,
            'device': self.device,
            'max_length': self.max_length,
            'min_length': self.min_length,
            'model_loaded': self.pipeline is not None,
            'cuda_available': torch.cuda.is_available()
        }
    
    @lru_cache(maxsize=100)
    def _cached_summarize(self, text_hash: str, text: str) -> str:
        """
        Cached summarization for repeated content
        
        Args:
            text_hash: Hash of the text for caching
            text: Text to summarize
            
        Returns:
            Cached or newly generated summary
        """
        # This is a synchronous version for caching
        # Note: In practice, you might want to implement async caching
        pass

# Utility functions for testing
async def test_summarizer():
    """Test the summarizer with sample text"""
    config = {
        'model_name': 'facebook/bart-large-cnn',
        'max_length': 150,
        'min_length': 50
    }
    
    summarizer = NewsSummarizer(config)
    
    sample_text = """
    Artificial intelligence (AI) is intelligence demonstrated by machines, in contrast to the natural intelligence displayed by humans and animals. Leading AI textbooks define the field as the study of "intelligent agents": any device that perceives its environment and takes actions that maximize its chance of successfully achieving its goals. Colloquially, the term "artificial intelligence" is often used to describe machines that mimic "cognitive" functions that humans associate with the human mind, such as "learning" and "problem solving".
    
    The scope of AI is disputed: as machines become increasingly capable, tasks considered to require "intelligence" are often removed from the definition of AI, a phenomenon known as the AI effect. A quip in Tesler's Theorem says "AI is whatever hasn't been done yet." For instance, optical character recognition is frequently excluded from things considered to be AI, having become a routine technology. Modern machine learning capabilities that are considered AI include successfully understanding human speech, competing at the highest level in strategic game systems, autonomously operating cars, intelligent routing in content delivery networks, and military simulations.
    
    Artificial intelligence was founded as an academic discipline in 1956, and in the years since has experienced several waves of optimism, followed by disappointment and the loss of funding (known as an "AI winter"), followed by new approaches, success and renewed funding. For most of its history, AI research has been divided into sub-fields that often fail to communicate with each other. These sub-fields are based on technical considerations, such as particular goals, the use of particular tools or the use of particular applications.
    """
    
    print("Testing summarizer...")
    print(f"Original text length: {len(sample_text.split())} words")
    
    summary = await summarizer.summarize(sample_text)
    print(f"Summary length: {len(summary.split())} words")
    print(f"Summary: {summary}")
    
    return summary

if __name__ == "__main__":
    # Test the summarizer
    asyncio.run(test_summarizer())