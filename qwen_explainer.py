import torch
from transformers import AutoModelForCausalLM, AutoTokenizer
from typing import Dict
import re

class qwen_Explainer:
    """Qwen 3B model - simplified and working"""
    
    def __init__(self, model_name="Qwen/Qwen2.5-3B-Instruct", device=None):
        self.device = "cuda" if torch.cuda.is_available() else "cpu"
        print(f"📥 Loading Qwen 3B model on {self.device.upper()}...")
        
        if torch.cuda.is_available():
            print(f"   GPU: {torch.cuda.get_device_name(0)}")
        
        # Load tokenizer
        self.tokenizer = AutoTokenizer.from_pretrained(
            model_name,
            trust_remote_code=True
        )
        
        # Load model
        self.model = AutoModelForCausalLM.from_pretrained(
            model_name,
            torch_dtype=torch.float16,
            device_map="auto",
            trust_remote_code=True,
            low_cpu_mem_usage=True
        )
        self.model.eval()
        
        if torch.cuda.is_available():
            allocated = torch.cuda.memory_allocated(0) / 1e9
            print(f"✅ Model loaded - VRAM used: {allocated:.1f} GB")
    
    def generate(self, prompt: str, max_new_tokens: int = 200) -> str:
        """Generate response from prompt"""
        messages = [{"role": "user", "content": prompt}]
        text = self.tokenizer.apply_chat_template(
            messages, 
            tokenize=False,
            add_generation_prompt=True
        )
        
        inputs = self.tokenizer(text, return_tensors='pt')
        inputs = {k: v.to(self.model.device) for k, v in inputs.items()}
        
        with torch.no_grad():
            outputs = self.model.generate(
                **inputs,
                max_new_tokens=max_new_tokens,
                do_sample=True,
                temperature=0.5,
                top_p=0.9,
                pad_token_id=self.tokenizer.eos_token_id
            )
        
        response = self.tokenizer.decode(outputs[0], skip_special_tokens=True)
        if response.startswith(text):
            response = response[len(text):].strip()
        
        # Remove any Chinese characters
        response = re.sub(r'[一-龥]', '', response)
        
        return response if response else "تم التحقق من البيانات."
    
    def generate_summary(self, record_id: int, rule_results: Dict) -> str:
        """Generate Arabic summary of validation results"""
        hard_errors = rule_results.get('hard_errors', [])
        warnings = rule_results.get('warnings', [])
        
        if not hard_errors and not warnings:
            return "✅ السجل صحيح ولا يحتوي على أخطاء"
        
        # Build rule list
        rule_list = []
        for e in hard_errors[:3]:
            rule_id = e.get('rule_id', '?')
            msg = e.get('message', 'خطأ في البيانات')
            rule_list.append(f"قاعدة {rule_id}: {msg[:100]}")
        
        for w in warnings[:2]:
            rule_id = w.get('rule_id', '?')
            msg = w.get('message', 'تحذير')
            rule_list.append(f"قاعدة {rule_id}: {msg[:100]}")
        
        rules_text = "\n".join(rule_list)
        
        prompt = f"""السجل {record_id} به هذه الأخطاء:
{rules_text}

اكتب شرحاً مختصراً بالعربية للمشكلة والحل المقترح:"""
        
        return self.generate(prompt, max_new_tokens=200)