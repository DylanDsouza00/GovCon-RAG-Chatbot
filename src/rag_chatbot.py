#rag_chatbot.py
from openai import OpenAI
import chromadb
from chromadb.config import Settings
from typing import List, Dict, Optional
from datetime import datetime
from .config import Config
from .data_processor import DataProcessor

class GovConRAGChatbot:
    """Advanced RAG Chatbot for Government Contracting FAQs"""
    
    def __init__(self, api_key: Optional[str] = None):
        self.api_key = api_key or Config.OPENAI_API_KEY
        self.client = OpenAI(api_key=self.api_key)
        self.conversation_history = []
        
        # User profile storage for personalized responses
        self.user_profile = {}
        self.assessment_complete = False
        
        # Initialize ChromaDB with persistence
        self.chroma_client = chromadb.PersistentClient(
            path=Config.CHROMA_DB_PATH
        )
        
        self.collection = self.chroma_client.get_or_create_collection(
            name="govcon_faqs",
            metadata={"description": "GovCon FAQ knowledge base"}
        )
        
        self.data_processor = DataProcessor()
    
    def get_embedding(self, text: str) -> List[float]:
        """Generate embeddings using OpenAI"""
        response = self.client.embeddings.create(
            model=Config.EMBEDDING_MODEL,
            input=text
        )
        return response.data[0].embedding
    
    def load_faqs_from_json(self, json_path: str) -> int:
        """Load and populate database from JSON file"""
        faqs = self.data_processor.load_from_json(json_path)
        self.populate_database(faqs)
        return len(faqs)
    
    def populate_database(self, faqs: List[Dict]):
        """Populate ChromaDB with FAQ documents"""
        documents = []
        embeddings = []
        metadatas = []
        ids = []
        
        for idx, faq in enumerate(faqs):
            doc_text = f"Question: {faq['question']}\nAnswer: {faq['answer']}"
            documents.append(doc_text)
            
            embedding = self.get_embedding(doc_text)
            embeddings.append(embedding)
            
            metadatas.append({
                "question": faq['question'],
                "category": faq.get('category', 'general'),
                "source": faq.get('source', 'unknown')
            })
            
            ids.append(f"faq_{idx}_{int(datetime.now().timestamp())}")
        
        # Add to collection
        self.collection.add(
            documents=documents,
            embeddings=embeddings,
            metadatas=metadatas,
            ids=ids
        )
        
        print(f"✓ Successfully added {len(documents)} FAQs to database")
    
    def update_user_profile(self, question: str, answer: str):
        """Store user's answer to assessment questions"""
        self.user_profile[question] = answer
    
    def get_user_context(self) -> str:
        """Generate context string from user profile for personalization"""
        if not self.user_profile:
            return ""
        
        context_parts = ["User's Business Profile (use this to personalize your response):"]
        
        # Build readable context from profile
        for question, answer in self.user_profile.items():
            context_parts.append(f"- {question}: {answer}")
        
        return "\n".join(context_parts)
    
    def set_assessment_complete(self, complete: bool = True):
        """Mark assessment as complete"""
        self.assessment_complete = complete
    
    def get_profile_summary(self) -> Dict:
        """Get a summary of the user profile for analytics"""
        return {
            "profile_complete": self.assessment_complete,
            "questions_answered": len(self.user_profile),
            "profile_data": self.user_profile
        }
    
    def search_similar_docs(self, query: str, 
                           category: Optional[str] = None,
                           n_results: int = None) -> Dict:
        """Search for similar documents with optional filtering"""
        n_results = n_results or Config.MAX_CONTEXT_DOCS
        query_embedding = self.get_embedding(query)
        
        where_filter = {"category": category} if category else None
        
        results = self.collection.query(
            query_embeddings=[query_embedding],
            n_results=n_results,
            where=where_filter
        )
        
        return results
    
    def generate_response(self, query: str, 
                         context_docs: List[str],
                         use_history: bool = True) -> str:
        """Generate response using OpenAI with context and user profile"""
        
        # Build context from retrieved documents
        context = "\n\n".join([
            f"Reference Document {i+1}:\n{doc}" 
            for i, doc in enumerate(context_docs)
        ])
        
        # Get user profile context
        user_context = self.get_user_context()
        
        # Build system message with personalization instructions
        system_content = """You are a knowledgeable and helpful assistant 
specializing in government contracting for small businesses. 

Your role is to:
1. Use the provided reference documents to answer questions accurately
2. Provide actionable, practical advice
3. Be conversational but professional
4. If information isn't in the references, acknowledge this and provide general guidance when appropriate"""
        
        # Add personalization instruction if user profile exists
        if user_context:
            system_content += """

IMPORTANT - PERSONALIZATION:
The user has completed a business assessment. Their specific business details are provided below.
You MUST tailor your responses to their situation:
- Reference their specific business model, size, and current status
- Prioritize advice relevant to their challenges and gaps
- Suggest next steps appropriate for their level of experience
- Address their specific weaknesses and leverage their strengths
- Make recommendations that fit their current resources and capabilities

Be specific and actionable based on their profile. Don't give generic advice."""
        
        messages = [
            {
                "role": "system",
                "content": system_content
            }
        ]
        
        # Add conversation history (last 4 exchanges for context)
        if use_history and len(self.conversation_history) > 0:
            messages.extend(self.conversation_history[-4:])
        
        # Build user prompt with all context
        user_prompt_parts = []
        
        if context:
            user_prompt_parts.append(f"Reference Documents:\n{context}")
        
        if user_context:
            user_prompt_parts.append(f"\n{user_context}")
        
        user_prompt_parts.append(f"\nUser Question: {query}")
        user_prompt_parts.append("\nProvide a helpful, personalized answer based on the information above.")
        
        user_prompt = "\n".join(user_prompt_parts)
        
        messages.append({
            "role": "user",
            "content": user_prompt
        })
        
        # Call OpenAI
        response = self.client.chat.completions.create(
            model=Config.CHAT_MODEL,
            messages=messages,
            temperature=Config.TEMPERATURE,
            max_tokens=Config.MAX_TOKENS
        )
        
        return response.choices[0].message.content
    
    def chat(self, user_query: str, use_history: bool = True) -> str:
        """Main chat function - retrieves context and generates personalized response"""
        
        # Add user query to conversation history
        self.conversation_history.append({
            "role": "user",
            "content": user_query
        })
        
        # Search for relevant documents
        search_results = self.search_similar_docs(user_query)
        context_docs = search_results['documents'][0] if search_results['documents'] else []
        
        # Generate response with context and user profile
        response = self.generate_response(
            user_query, 
            context_docs, 
            use_history
        )
        
        # Add assistant response to history
        self.conversation_history.append({
            "role": "assistant",
            "content": response
        })
        
        return response
    
    def clear_history(self):
        """Clear conversation history only (keep user profile)"""
        self.conversation_history = []
    
    def reset_profile(self):
        """Reset user profile and assessment status"""
        self.user_profile = {}
        self.assessment_complete = False
    
    def clear_all(self):
        """Clear both conversation history and user profile"""
        self.clear_history()
        self.reset_profile()
    
    def get_collection_stats(self) -> Dict:
        """Get database statistics"""
        count = self.collection.count()
        return {
            "total_documents": count,
            "collection_name": self.collection.name,
            "user_profile_complete": self.assessment_complete,
            "questions_answered": len(self.user_profile)
        }
    
    def export_user_profile(self) -> Dict:
        """Export user profile for saving/logging"""
        return {
            "profile": self.user_profile,
            "assessment_complete": self.assessment_complete,
            "timestamp": datetime.now().isoformat()
        }
    
    def import_user_profile(self, profile_data: Dict):
        """Import previously saved user profile"""
        self.user_profile = profile_data.get("profile", {})
        self.assessment_complete = profile_data.get("assessment_complete", False)
        print(f"✓ Imported user profile with {len(self.user_profile)} questions")