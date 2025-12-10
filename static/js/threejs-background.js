class ThreeJSBackground {
    constructor() {
        this.scene = null;
        this.camera = null;
        this.renderer = null;
        this.particles = null;
        this.mouseX = 0;
        this.mouseY = 0;
        
        this.init();
        this.animate();
    }
    
    init() {
        // Scene
        this.scene = new THREE.Scene();
        
        // Camera
        this.camera = new THREE.PerspectiveCamera(75, window.innerWidth / window.innerHeight, 1, 1000);
        this.camera.position.z = 50;
        
        // Renderer
        this.renderer = new THREE.WebGLRenderer({ alpha: true, antialias: true });
        this.renderer.setSize(window.innerWidth, window.innerHeight);
        this.renderer.setClearColor(0x000000, 0);
        
        const container = document.getElementById('threejs-background');
        if (container) {
            container.appendChild(this.renderer.domElement);
        }
        
        // Particles
        this.createParticles();
        
        // Lighting
        const ambientLight = new THREE.AmbientLight(0xffffff, 0.5);
        this.scene.add(ambientLight);
        
        const pointLight = new THREE.PointLight(0x6366f1, 1);
        pointLight.position.set(50, 50, 50);
        this.scene.add(pointLight);
        
        // Mouse move event
        document.addEventListener('mousemove', (event) => {
            this.mouseX = (event.clientX - window.innerWidth / 2) * 0.0005;
            this.mouseY = (event.clientY - window.innerHeight / 2) * 0.0005;
        });
        
        // Window resize
        window.addEventListener('resize', () => this.onWindowResize());
    }
    
    createParticles() {
        const geometry = new THREE.BufferGeometry();
        const vertices = [];
        const colors = [];
        
        const colorPalette = [
            new THREE.Color(0x6366f1), // Primary blue
            new THREE.Color(0x8b5cf6), // Purple
            new THREE.Color(0x10b981), // Green
            new THREE.Color(0xf59e0b), // Amber
            new THREE.Color(0xec4899)  // Pink
        ];
        
        for (let i = 0; i < 1000; i++) {
            // Position
            vertices.push(
                (Math.random() - 0.5) * 200,
                (Math.random() - 0.5) * 200,
                (Math.random() - 0.5) * 200
            );
            
            // Color
            const color = colorPalette[Math.floor(Math.random() * colorPalette.length)];
            colors.push(color.r, color.g, color.b);
        }
        
        geometry.setAttribute('position', new THREE.Float32BufferAttribute(vertices, 3));
        geometry.setAttribute('color', new THREE.Float32BufferAttribute(colors, 3));
        
        const material = new THREE.PointsMaterial({
            size: 2,
            vertexColors: true,
            transparent: true,
            opacity: 0.8,
            blending: THREE.AdditiveBlending
        });
        
        this.particles = new THREE.Points(geometry, material);
        this.scene.add(this.particles);
    }
    
    animate() {
        requestAnimationFrame(() => this.animate());
        
        if (this.particles) {
            this.particles.rotation.x += 0.001;
            this.particles.rotation.y += 0.002;
            
            // Mouse interaction
            this.particles.rotation.x += this.mouseY;
            this.particles.rotation.y += this.mouseX;
            
            // Pulsating effect
            const time = Date.now() * 0.001;
            this.particles.scale.setScalar(1 + Math.sin(time) * 0.1);
        }
        
        this.renderer.render(this.scene, this.camera);
    }
    
    onWindowResize() {
        this.camera.aspect = window.innerWidth / window.innerHeight;
        this.camera.updateProjectionMatrix();
        this.renderer.setSize(window.innerWidth, window.innerHeight);
    }
}

// Initialize Three.js background
document.addEventListener('DOMContentLoaded', () => {
    new ThreeJSBackground();
});