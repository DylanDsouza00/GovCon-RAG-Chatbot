#rag_chatbot.py
from openai import OpenAI
import chromadb
from chromadb.config import Settings
from typing import List, Dict, Optional
from datetime import datetime
from .config import Config
from .data_processor import DataProcessor
import json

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
    
    def generate_assessment_summary(self, responses: Dict[str, str], user_info: Optional[Dict] = None) -> Dict:
        """Produce structured summary (overview, strengths, weaknesses, recommendations)."""
        if not responses:
            raise ValueError("Assessment responses are required to build a summary.")

        profile_lines = [f"{question}: {answer}" for question, answer in responses.items()]
        profile_block = "\n".join(profile_lines)

        user_context = ""
        if user_info:
            full_name = " ".join(filter(None, [user_info.get("first_name"), user_info.get("last_name")])).strip()
            identifier = full_name or user_info.get("email", "the company")
            user_context = f"The company representative is {identifier}."

        prompt = f"""
You are an experienced government contracting advisor. Review the assessment notes below and write a concise summary.
Assessment Notes:
{profile_block}
{user_context}

Return JSON with the exact keys:
- "overview": string (2-3 sentences describing current state)
- "strengths": array of short bullet strings (2-5 items)
- "weaknesses": array of short bullet strings (2-5 items)
- "recommendations": array of practical next-step bullet strings (2-5 items)
- "plan_of_action": object with keys "immediate", "30_days", "60_days", "90_days"; each value is an array (2-4 concise action items) that builds a phased plan
Ensure the JSON is valid and does not include Markdown code fences.
"""

        try:
            response = self.client.chat.completions.create(
                model=Config.CHAT_MODEL,
                messages=[
                    {"role": "system", "content": "You analyze assessment responses for a GovCon advisor firm."},
                    {"role": "user", "content": prompt},
                ],
                temperature=0.4,
                max_tokens=500,
            )
            content = response.choices[0].message.content.strip()
        except Exception as exc:
            print(f"OpenAI summary generation failed: {exc}")
            return self._build_fallback_summary(responses)

        try:
            data = json.loads(content)
        except json.JSONDecodeError:
            # Handle code fence or extra text formats
            if "```" in content:
                fenced = content.split("```")
                for block in fenced:
                    block = block.strip()
                    if not block:
                        continue
                    if block.startswith("json"):
                        block = block.split("\n", 1)[1] if "\n" in block else ""
                    try:
                        data = json.loads(block)
                        break
                    except json.JSONDecodeError:
                        continue
                else:
                    data = {}
            else:
                data = {}

        if not isinstance(data, dict):
            data = {}

        overview = data.get("overview") if isinstance(data.get("overview"), str) else None
        strengths = data.get("strengths") if isinstance(data.get("strengths"), list) else None
        weaknesses = data.get("weaknesses") if isinstance(data.get("weaknesses"), list) else None
        recommendations = data.get("recommendations") if isinstance(data.get("recommendations"), list) else None
        plan_of_action = self._normalize_plan_of_action(data.get("plan_of_action"))

        if not overview or not strengths or not weaknesses or not recommendations or not plan_of_action:
            return self._build_fallback_summary(responses)

        return {
            "overview": overview,
            "strengths": strengths,
            "weaknesses": weaknesses,
            "recommendations": recommendations,
            "plan_of_action": plan_of_action,
        }

    def _build_fallback_summary(self, responses: Dict[str, str]) -> Dict:
        total_questions = len(responses)
        yes_answers = sum("yes" in answer.lower() for answer in responses.values())
        no_answers = sum("no" in answer.lower() for answer in responses.values())

        overview = (
            "Based on the completed assessment, the company provided "
            f"{total_questions} responses. Several capabilities appear established, "
            "though there are areas that need further development."
        )
        if yes_answers > no_answers:
            overview += " Strength-related answers outweigh gaps, indicating solid baseline readiness."
        elif no_answers > yes_answers:
            overview += " Responses highlight more capability gaps than strengths, suggesting focused improvements are needed."

        strengths = []
        weaknesses = []

        for question, answer in responses.items():
            answer_lower = answer.lower()
            if any(keyword in answer_lower for keyword in ["yes", "completed", "in place", "multiple times", "solid"]):
                strengths.append(f"{question} — {answer}")
            elif any(keyword in answer_lower for keyword in ["no", "not", "in progress", "working on it", "limited", "lack"]):
                weaknesses.append(f"{question} — {answer}")

        if not strengths:
            strengths.append("The assessment responses did not highlight obvious strengths, indicating an opportunity to formalize current capabilities.")
        if not weaknesses:
            weaknesses.append("No immediate weaknesses were identified in the responses, but continued monitoring is recommended.")

        recommendations = []
        for item in weaknesses:
            focus_area = item.split(" — ")[0]
            recommendations.append(f"Develop a targeted plan to improve: {focus_area}.")

        if not recommendations:
            recommendations.append("Continue reinforcing existing strengths and schedule periodic reviews to maintain momentum.")

        plan_of_action = self._build_fallback_plan(recommendations)

        return {
            "overview": overview,
            "strengths": strengths,
            "weaknesses": weaknesses,
            "recommendations": recommendations,
            "plan_of_action": plan_of_action,
        }

    def _normalize_plan_of_action(self, plan_data: Optional[Dict]) -> Optional[Dict[str, List[str]]]:
        if not isinstance(plan_data, dict):
            return None
        plan: Dict[str, List[str]] = {}
        for key in ["immediate", "30_days", "60_days", "90_days"]:
            value = plan_data.get(key)
            items: List[str] = []
            if isinstance(value, list):
                for item in value:
                    if isinstance(item, str):
                        stripped = item.strip()
                        if stripped:
                            items.append(stripped)
            elif isinstance(value, str):
                stripped = value.strip()
                if stripped:
                    items.append(stripped)
            plan[key] = items
        if any(plan.values()):
            return plan
        return None

    def _build_fallback_plan(self, recommendations: List[str]) -> Dict[str, List[str]]:
        plan_keys = ["immediate", "30_days", "60_days", "90_days"]
        plan: Dict[str, List[str]] = {key: [] for key in plan_keys}

        if recommendations:
            for idx, rec in enumerate(recommendations):
                key = plan_keys[min(idx, len(plan_keys) - 1)]
                plan[key].append(rec)
        else:
            plan["immediate"] = ["Review assessment responses and confirm priority areas."]
            plan["30_days"] = ["Assign owners to each focus area and schedule planning sessions."]
            plan["60_days"] = ["Implement core process improvements and track progress."]
            plan["90_days"] = ["Evaluate outcomes and refine the go-to-market strategy."]

        for key in plan_keys:
            if not plan[key]:
                plan[key] = ["Define specific actions for this timeframe."]

        return plan