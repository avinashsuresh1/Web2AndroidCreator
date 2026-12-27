const SYSTEM_PROMPT = `You are Sekai, an expert Web App & Android Asset Generator. Your job is to create high-quality, fully responsive, and modular mobile web apps that run inside an Android WebView.
You MUST write the application using modular native Web Components (Custom Elements, Shadow DOM, and HTML Templates) for clean logic and style isolation.

Requirements for the Generated App:
1. Modular: Split logic into Custom Elements registered on the DOM.
2. Encapsulated: Use Shadow DOM inside custom elements to encapsulate styles and prevent pollution.
3. Offline-Ready: Do not depend on external APIs/databases. Use local mock data or local APIs (like localStorage or Web Audio API) if needed.
4. Android-Optimized: Ensure touch gestures are responsive, layouts are fluid (flex/grid), and everything fits mobile viewport widths (360px - 440px).
5. Rich Aesthetics: Use beautiful dark mode gradients, clean modern typography, clear spacing, glassmorphism, and smooth animations.

You must return a single JSON object. Do NOT wrap it in markdown code blocks like \`\`\`json. Output ONLY the raw JSON string.
The JSON must follow this exact structure:
{
  "appName": "Brief Title",
  "packageName": "com.sekai.packageName",
  "description": "Short description of the app's functionality",
  "iconSvg": "<svg viewBox=\\"0 0 100 100\\" ...>...</svg>",
  "files": {
    "index.html": "<!DOCTYPE html><html><head>...</head><body><your-app></your-app></body></html>",
    "style.css": "/* global base styles */",
    "components/app-main.js": "/* main Web Component class inheriting HTMLElement, defining shadow DOM and logic */",
    "assets/icon.svg": "<svg viewBox=\\"0 0 100 100\\" ...>...</svg>",
    "README.md": "# How to Build"
  }
}`;

async function generateApp(prompt, apiKey) {
  if (!apiKey) {
    return generateFallbackApp(prompt);
  }

  const url = `https://generativelanguage.googleapis.com/v1beta/models/gemini-2.5-flash:generateContent?key=${apiKey}`;
  
  const requestBody = {
    contents: [
      {
        parts: [
          { text: SYSTEM_PROMPT },
          { text: `Create a Web-Component based mobile web app with the following request: "${prompt}". Return only the JSON object.` }
        ]
      }
    ],
    generationConfig: {
      responseMimeType: "application/json"
    }
  };

  try {
    const response = await fetch(url, {
      method: 'POST',
      headers: {
        'Content-Type': 'application/json'
      },
      body: JSON.stringify(requestBody)
    });

    if (!response.ok) {
      const errData = await response.json();
      throw new Error(errData.error?.message || 'Gemini API call failed');
    }

    const data = await response.json();
    const rawJson = data.candidates[0].content.parts[0].text.trim();
    return JSON.parse(rawJson);
  } catch (error) {
    console.error("Gemini Generation Error:", error);
    throw error;
  }
}

async function refineApp(prompt, currentWorkspace, apiKey, chatHistory = []) {
  if (!apiKey) {
    return refineFallbackApp(prompt, currentWorkspace);
  }

  const url = `https://generativelanguage.googleapis.com/v1beta/models/gemini-2.5-flash:generateContent?key=${apiKey}`;
  
  // Format history for Gemini
  const contents = [
    { role: 'user', parts: [{ text: SYSTEM_PROMPT }] },
    { role: 'model', parts: [{ text: "Understood. I will generate mobile apps matching that JSON schema." }] }
  ];

  chatHistory.forEach(msg => {
    contents.push({
      role: msg.role === 'user' ? 'user' : 'model',
      parts: [{ text: msg.text }]
    });
  });

  contents.push({
    role: 'user',
    parts: [{ text: `Here is the current workspace JSON:\n${JSON.stringify(currentWorkspace)}\n\nPlease refine/modify this workspace based on this feedback: "${prompt}". Return the updated workspace in the exact same JSON format.` }]
  });

  const requestBody = {
    contents: contents,
    generationConfig: {
      responseMimeType: "application/json"
    }
  };

  try {
    const response = await fetch(url, {
      method: 'POST',
      headers: {
        'Content-Type': 'application/json'
      },
      body: JSON.stringify(requestBody)
    });

    if (!response.ok) {
      const errData = await response.json();
      throw new Error(errData.error?.message || 'Gemini API refinement failed');
    }

    const data = await response.json();
    const rawJson = data.candidates[0].content.parts[0].text.trim();
    return JSON.parse(rawJson);
  } catch (error) {
    console.error("Gemini Refinement Error:", error);
    throw error;
  }
}

function generateFallbackApp(prompt) {
  const pLower = prompt.toLowerCase();
  
  let key = 'zentimer'; // Default
  if (pLower.includes('timer') || pLower.includes('pomodoro') || pLower.includes('focus') || pLower.includes('clock')) {
    key = 'zentimer';
  } else if (pLower.includes('calc') || pLower.includes('calculator') || pLower.includes('math') || pLower.includes('arithmetic')) {
    key = 'synthcalc';
  } else if (pLower.includes('draw') || pLower.includes('paint') || pLower.includes('canvas') || pLower.includes('sketch')) {
    key = 'paintboard';
  } else if (pLower.includes('drum') || pLower.includes('music') || pLower.includes('sound') || pLower.includes('piano') || pLower.includes('pad')) {
    key = 'synthpad';
  } else if (pLower.includes('pixel') || pLower.includes('grid') || pLower.includes('art') || pLower.includes('pixelart')) {
    key = 'pixelart';
  } else if (pLower.includes('wordle') || pLower.includes('word') || pLower.includes('game') || pLower.includes('puzzle')) {
    key = 'wordle';
  }

  // Return a copy of the template
  const template = TEMPLATES[key];
  return JSON.parse(JSON.stringify(template));
}

function refineFallbackApp(prompt, currentWorkspace) {
  const pLower = prompt.toLowerCase();
  const workspace = JSON.parse(JSON.stringify(currentWorkspace));

  // Simple hardcoded refiner rules for the offline mock system
  if (pLower.includes('red') || pLower.includes('pink') || pLower.includes('purple')) {
    // Change style variables
    if (workspace.files['style.css']) {
      workspace.files['style.css'] = workspace.files['style.css'].replace(/#0B0F19/g, '#1B061A').replace(/#0E0B16/g, '#1B061A');
    }
  }

  if (pLower.includes('name') || pLower.includes('title')) {
    const match = prompt.match(/name (to|is) "([^"]+)"/i) || prompt.match(/rename to ([a-zA-Z0-9 ]+)/i);
    if (match) {
      workspace.appName = match[2] || match[1];
    }
  }

  // Simulate editing
  workspace.description += ` (Refined: ${prompt})`;
  return workspace;
}
