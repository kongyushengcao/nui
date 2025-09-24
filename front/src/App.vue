<template>
  <div id="app">
    <!-- 左侧导航栏 -->
    <LeftSidebar :currentView="currentView" @navigate="handleNavigation" />

    <!-- 主内容区域 -->
    <main class="main-content">
      <h1>Three.js GLB 模型查看器</h1>

      <!-- 根据 currentView 动态渲染不同的功能组件 -->
      <div class="content-area">
        <TextTo3DView
          v-if="currentView === 'textTo3D'"
          @model-generated="handleModelGenerated"
          :initialDescription="textDescriptionFor3D"
        />
        <ImageAnalysisView
          v-if="currentView === 'imageAnalysis'"
          @navigate="handleNavigation"
          @set-text-description-for-3d="setTextDescriptionFor3D"
        />
        <!-- 其他视图组件将在这里添加 -->
      </div>

      <!-- 3D 场景显示区域 -->
      <ThreeScene :modelPath="generatedModelPath" :rotationSpeed="0.005" />
    </main>
  </div>
</template>

<script setup>
import { ref } from 'vue';
import ThreeScene from './components/ThreeScene.vue';
import LeftSidebar from './components/LeftSidebar.vue';
import TextTo3DView from './views/TextTo3DView.vue';
import ImageAnalysisView from './views/ImageAnalysisView.vue';

// 响应式状态
const currentView = ref('textTo3D'); // 默认显示文本生成3D模型视图
const generatedModelPath = ref(''); // 存储生成的 GLB 模型的路径
const textDescriptionFor3D = ref(''); // 用于从图片分析视图传递文本到3D生成视图

// 处理导航事件
const handleNavigation = (view) => {
  currentView.value = view;
  // 当导航到其他视图时，清空用于3D生成的文本描述
  if (view !== 'textTo3D') {
    textDescriptionFor3D.value = '';
  }
};

// 处理模型生成事件，接收生成的模型路径
const handleModelGenerated = (path) => {
  generatedModelPath.value = path;
  console.log('App.vue received generated model path:', path);
  // 可以在这里添加一个通知或指示模型已加载
};

// 处理从图片分析视图接收到的文本描述，并切换到文本生成3D视图
const setTextDescriptionFor3D = (description) => {
  textDescriptionFor3D.value = description;
  currentView.value = 'textTo3D'; // 自动切换到文本生成3D模型视图
};
</script>

<style>
/* 全局样式 */
body {
  margin: 0;
  padding: 0;
  background-color: #f0f2f5; /* 略微灰色的背景 */
}

#app {
  font-family: Avenir, Helvetica, Arial, sans-serif;
  -webkit-font-smoothing: antialiased;
  -moz-osx-font-smoothing: grayscale;
  text-align: center;
  color: #2c3e50;
  display: flex; /* 使用 flex 布局实现侧边栏和主内容区域 */
  min-height: 100vh; /* 确保应用占据整个视口高度 */
}

.main-content {
  margin-left: 200px; /* 为左侧侧边栏留出空间 */
  flex-grow: 1; /* 占据剩余的所有空间 */
  padding: 20px;
  box-sizing: border-box; /* 确保 padding 不会增加宽度 */
  text-align: left; /* 主内容区域文本左对齐 */
}

h1 {
  margin-top: 0;
  margin-bottom: 30px;
  color: #333;
  text-align: center; /* 标题居中 */
}

.content-area {
  margin-bottom: 40px;
  background-color: #ffffff;
  padding: 20px;
  border-radius: 8px;
  box-shadow: 0 4px 15px rgba(0, 0, 0, 0.08);
}
</style>