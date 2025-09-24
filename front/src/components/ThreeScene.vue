<!-- src/components/ThreeScene.vue -->
<template>
  <div ref="threeContainer" class="three-container">
    <p v-if="!modelPath && !currentModel" class="placeholder-message">请在左侧导航栏选择功能并生成模型。</p>
  </div>
</template>

<script setup>
import { ref, onMounted, onUnmounted, watch } from 'vue';
import * as THREE from 'three';
import { GLTFLoader } from 'three/addons/loaders/GLTFLoader.js';

// 定义 props
const props = defineProps({
  modelPath: { // 用于指定 .glb 文件的路径
    type: String,
    default: '' // 默认不加载模型
  },
  rotationSpeed: {
    type: Number,
    default: 0.005 // 默认旋转速度
  }
});

const threeContainer = ref(null); // 用于挂载 Three.js 渲染器的 DOM 元素

let scene, camera, renderer, currentModel, animationFrameId;

const initThree = () => {
  // 1. 场景 (Scene)
  scene = new THREE.Scene();
  scene.background = new THREE.Color(0xf0f0f0); // 设置背景颜色

  // 2. 摄像机 (Camera)
  // 使用容器的实际宽高比
  camera = new THREE.PerspectiveCamera(
    75,
    threeContainer.value.clientWidth / threeContainer.value.clientHeight,
    0.1,
    1000
  );
  camera.position.z = 5; // 初始相机位置

  // 3. 渲染器 (Renderer)
  renderer = new THREE.WebGLRenderer({ antialias: true });
  renderer.setSize(threeContainer.value.clientWidth, threeContainer.value.clientHeight);
  renderer.setPixelRatio(window.devicePixelRatio); // 优化高DPI屏幕显示
  threeContainer.value.appendChild(renderer.domElement);

  // 4. 光源 (Light) - GLTF 模型通常需要光源
  const ambientLight = new THREE.AmbientLight(0xffffff, 0.8); // 增加环境光强度
  scene.add(ambientLight);
  const directionalLight = new THREE.DirectionalLight(0xffffff, 1); // 增加平行光强度
  directionalLight.position.set(1, 1, 1).normalize(); // 设置光源方向
  scene.add(directionalLight);

  // 初始加载模型（如果 modelPath 在组件挂载时就有值）
  if (props.modelPath) {
    loadModel(props.modelPath);
  }

  // 5. 动画循环
  animate();

  // 6. 处理窗口大小变化
  window.addEventListener('resize', onWindowResize);
};

const loadModel = (path) => {
  // 如果路径为空，则移除当前模型并停止加载
  if (!path) {
    if (currentModel) {
      scene.remove(currentModel);
      disposeObject(currentModel); // 彻底清理旧模型资源
      currentModel = null;
    }
    return;
  }

  // 移除旧模型（如果有的话）
  if (currentModel) {
    scene.remove(currentModel);
    disposeObject(currentModel); // 彻底清理旧模型资源
    currentModel = null;
  }

  const loader = new GLTFLoader();
  loader.load(
    path,
    (gltf) => {
      currentModel = gltf.scene;
      
      // 自动调整模型大小和位置，使其居中并适合视图
      const box = new THREE.Box3().setFromObject(currentModel);
      const center = box.getCenter(new THREE.Vector3());
      const size = box.getSize(new THREE.Vector3());

      // 将模型中心移到世界坐标原点
      currentModel.position.x += (currentModel.position.x - center.x);
      currentModel.position.y += (currentModel.position.y - center.y);
      currentModel.position.z += (currentModel.position.z - center.z);

      // 缩放模型使其适合视图
      const maxDim = Math.max(size.x, size.y, size.z);
      const fov = camera.fov * (Math.PI / 180); // 将 FOV 从度转换为弧度
      let cameraZ = Math.abs(maxDim / 2 / Math.tan(fov / 2));
      cameraZ *= 1.2; // 留一些边距，使模型不会完全填满屏幕
      camera.position.z = cameraZ;
      camera.lookAt(0, 0, 0); // 确保相机看向模型中心

      scene.add(currentModel);
      console.log('Model loaded:', path);
    },
    (xhr) => {
      console.log((xhr.loaded / xhr.total * 100) + '% loaded');
    },
    (error) => {
      console.error('An error occurred while loading the model:', error);
      // 可以在这里添加一个视觉提示，例如显示错误文本
    }
  );
};

// 辅助函数：彻底清理 Three.js 对象及其几何体和材质
const disposeObject = (object) => {
  object.traverse((node) => {
    if (node.isMesh) {
      if (node.geometry) {
        node.geometry.dispose();
      }
      if (node.material) {
        if (Array.isArray(node.material)) {
          node.material.forEach(material => material.dispose());
        } else {
          node.material.dispose();
        }
      }
    }
  });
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
}, { immediate: true }); // immediate: true 确保在组件挂载时如果 modelPath 有值也会立即触发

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
  if (scene) {
    disposeObject(scene); // 清理场景中的所有对象
    scene = null;
  }
  camera = null;
  renderer = null;
  currentModel = null;
});
</script>

<style scoped>
.three-container {
  width: 100%;
  height: 600px; /* 增加高度以便更好地展示模型 */
  background-color: #eee;
  display: flex;
  justify-content: center;
  align-items: center;
  position: relative; /* 用于占位符消息定位 */
  border-radius: 8px;
  overflow: hidden; /* 确保模型不会溢出容器 */
}

.placeholder-message {
  position: absolute;
  color: #888;
  font-size: 1.2em;
  text-align: center;
  padding: 20px;
}
</style>