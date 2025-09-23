<!-- src/components/ThreeScene.vue -->
<template>
  <div ref="threeContainer" class="three-container"></div>
</template>

<script setup>
import { ref, onMounted, onUnmounted, watch } from 'vue';
import * as THREE from 'three';
import { GLTFLoader } from 'three/addons/loaders/GLTFLoader.js'; // 导入 GLTFLoader

// 定义 props
const props = defineProps({
  modelPath: { // 新增：用于指定 .glb 文件的路径
    type: String,
    default: '' // 默认不加载模型
  },
  boxColor: { // 保持原有的 boxColor，但加载模型后可能不再需要
    type: String,
    default: '#007bff'
  },
  rotationSpeed: {
    type: Number,
    default: 0.01
  }
});

const threeContainer = ref(null); // 用于挂载 Three.js 渲染器的 DOM 元素

let scene, camera, renderer, currentModel, animationFrameId; // 将 cube 改为 currentModel

const initThree = () => {
  // 1. 场景 (Scene)
  scene = new THREE.Scene();
  scene.background = new THREE.Color(0xf0f0f0); // 设置背景颜色

  // 2. 摄像机 (Camera)
  camera = new THREE.PerspectiveCamera(
    75, // 视野角度 (FOV)
    window.innerWidth / window.innerHeight, // 宽高比
    0.1, // 近裁剪面
    1000 // 远裁剪面
  );
  camera.position.z = 5;

  // 3. 渲染器 (Renderer)
  renderer = new THREE.WebGLRenderer({ antialias: true });
  renderer.setSize(threeContainer.value.clientWidth, threeContainer.value.clientHeight);
  threeContainer.value.appendChild(renderer.domElement);

  // 4. 光源 (Light) - GLTF 模型通常需要光源
  const ambientLight = new THREE.AmbientLight(0xffffff, 0.8); // 增加环境光强度
  scene.add(ambientLight);
  const directionalLight = new THREE.DirectionalLight(0xffffff, 1); // 增加平行光强度
  directionalLight.position.set(1, 1, 1).normalize();
  scene.add(directionalLight);

  // 初始加载模型
  if (props.modelPath) {
    loadModel(props.modelPath);
  } else {
    // 如果没有提供模型路径，可以 fallback 到之前的立方体
    const geometry = new THREE.BoxGeometry(1, 1, 1);
    const material = new THREE.MeshBasicMaterial({ color: props.boxColor });
    currentModel = new THREE.Mesh(geometry, material);
    scene.add(currentModel);
  }

  // 5. 动画循环
  animate();

  // 6. 处理窗口大小变化
  window.addEventListener('resize', onWindowResize);
};

const loadModel = (path) => {
  if (!path) return;

  // 移除旧模型（如果有的话）
  if (currentModel) {
    scene.remove(currentModel);
    // 彻底清理旧模型的几何体和材质
    currentModel.traverse((object) => {
      if (object.isMesh) {
        if (object.geometry) object.geometry.dispose();
        if (object.material) {
          if (Array.isArray(object.material)) {
            object.material.forEach(material => material.dispose());
          } else {
            object.material.dispose();
          }
        }
      }
    });
    currentModel = null;
  }

  const loader = new GLTFLoader();
  loader.load(
    path,
    (gltf) => {
      currentModel = gltf.scene;
      currentModel.position.set(0, 0, 0); // 将模型放置在场景中心
      // 调整模型大小，如果模型太大或太小
      // currentModel.scale.set(0.5, 0.5, 0.5);
      scene.add(currentModel);
      console.log('Model loaded:', path);
    },
    (xhr) => {
      console.log((xhr.loaded / xhr.total * 100) + '% loaded');
    },
    (error) => {
      console.error('An error occurred while loading the model:', error);
    }
  );
};

const animate = () => {
  animationFrameId = requestAnimationFrame(animate);

  if (currentModel) {
    currentModel.rotation.x += props.rotationSpeed; // 使用 props 的旋转速度
    currentModel.rotation.y += props.rotationSpeed;
  }

  renderer.render(scene, camera);
};

const onWindowResize = () => {
  if (camera && renderer && threeContainer.value) {
    camera.aspect = threeContainer.value.clientWidth / threeContainer.value.clientHeight;
    camera.updateProjectionMatrix();
    renderer.setSize(threeContainer.value.clientWidth, threeContainer.value.clientHeight);
  }
};

// 监听 modelPath 变化以加载新模型
watch(() => props.modelPath, (newPath) => {
  loadModel(newPath);
});

// 监听 boxColor 变化以更新 Three.js 对象 (如果 fallback 到立方体)
watch(() => props.boxColor, (newColor) => {
  if (currentModel && currentModel.isMesh && currentModel.material.isMeshBasicMaterial) {
    currentModel.material.color.set(newColor);
  }
});

// Vue 组件挂载时初始化 Three.js
onMounted(() => {
  if (threeContainer.value) {
    initThree();
  }
});

// Vue 组件卸载时清理 Three.js 资源
onUnmounted(() => {
  cancelAnimationFrame(animationFrameId); // 停止动画循环
  window.removeEventListener('resize', onWindowResize);

  if (renderer) {
    renderer.dispose(); // 释放 WebGL 资源
    renderer.domElement.remove(); // 移除 DOM 元素
  }
  // 遍历场景中的所有对象并释放其几何体和材质
  scene.traverse((object) => {
    if (object.isMesh) {
      if (object.geometry) {
        object.geometry.dispose();
      }
      if (object.material) {
        if (Array.isArray(object.material)) {
          object.material.forEach(material => material.dispose());
        } else {
          object.material.dispose();
        }
      }
    }
  });
  // 清空场景
  scene = null;
  camera = null;
  renderer = null;
  currentModel = null;
});
</script>

<style scoped>
.three-container {
  width: 100%;
  height: 400px;
  background-color: #eee;
  display: flex;
  justify-content: center;
  align-items: center;
}
</style>