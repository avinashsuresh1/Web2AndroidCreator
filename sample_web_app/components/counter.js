class MyCounter extends HTMLElement {
  constructor() {
    super();
    this.attachShadow({ mode: 'open' });
    this.count = 0;
  }

  connectedCallback() {
    this.render();
    this.setupListeners();
  }

  setupListeners() {
    this.shadowRoot.getElementById('btn-add').addEventListener('click', () => {
      this.count++;
      this.updateDisplay();
    });

    this.shadowRoot.getElementById('btn-sub').addEventListener('click', () => {
      this.count--;
      this.updateDisplay();
    });
  }

  updateDisplay() {
    this.shadowRoot.getElementById('count-value').textContent = this.count;
  }

  render() {
    this.shadowRoot.innerHTML = `
      <style>
        .counter-container {
          display: flex;
          flex-direction: column;
          align-items: center;
          gap: 15px;
        }
        .display {
          font-size: 3rem;
          font-weight: bold;
          color: #10B981;
        }
        .buttons {
          display: flex;
          gap: 10px;
        }
        button {
          background-color: #374151;
          color: white;
          border: none;
          padding: 10px 20px;
          font-size: 1.1rem;
          border-radius: 8px;
          cursor: pointer;
          transition: background-color 0.2s;
        }
        button:hover {
          background-color: #4B5563;
        }
        button:active {
          transform: scale(0.95);
        }
      </style>
      <div class="counter-container">
        <div class="display" id="count-value">0</div>
        <div class="buttons">
          <button id="btn-sub">- Decrease</button>
          <button id="btn-add">+ Increase</button>
        </div>
      </div>
    `;
  }
}

customElements.define('my-counter', MyCounter);
