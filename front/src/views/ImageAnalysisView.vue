<!-- src/views/ImageAnalysisView.vue -->
<template>
  <div class="image-analysis-container">
    <h2>图片分析</h2>
    <div class="form-group">
      <label for="imageUpload">上传图片:</label>
      <input
        type="file"
        id="imageUpload"
        @change="handleFileChange"
        accept="image/*" 
        class="file-input"
      />
      <p v-if="selectedFile" class="selected-file-info">已选择文件: {{ selectedFile.name }}</p>
      <p v-else class="selected-file-info">未选择任何图片</p>
    </div>

    <div class="form-group">
      <label for="userPrompt">自定义分析指令 (可选):</label>
      <textarea
        id="userPrompt"
        v-model="userPrompt"
        rows="3"
        placeholder="例如: 详细描述图片中的主要物体和颜色"
        class="text-input"
      ></textarea>
    </div>

    <div class="form-group">
      <label for="maxTokens">最大生成Tokens数 (500-3000):</label>
      <input
        type="number"
        id="maxTokens"
        v-model.number="maxTokens"
        min="500"
        max="3000"
        class="input-field"
      />
    </div>

    <button @click="analyzeImageHandler" :disabled="isLoading || !selectedFile" class="analyze-button">
      {{ isLoading ? '分析中...' : '分析图片' }}
    </button>

    <p v-if="errorMessage" class="error-message">{{ errorMessage }}</p>

    <div v-if="analysisResult" class="analysis-result">
      <h3>分析结果:</h3>
      <p>{{ analysisResult }}</p>
      <button @click="useResultFor3D" class="use-for-3d-button">使用此描述生成3D模型</button>
    </div>
  </div>
</template>

<script setup>
import { ref, defineEmits } from 'vue';
import { analyzeImage } from '../api/modelService'; // 导入 API 服务

const selectedFile = ref(null);
const userPrompt = ref("请详细描述这张图片的主要内容，包括人物、物体、颜色等细节，说明出每个部分对应的简单几何模型，便于后续3D模型生成。模型使用简单几何物体（trimesh库），描述无需过多，避免复杂内容。");
const maxTokens = ref(1500);
const isLoading = ref(false);
const errorMessage = ref('');
const analysisResult = ref(''); // 存储最终的分析描述

const emits = defineEmits(['navigate', 'set-text-description-for-3d']);

// 处理文件选择事件
const handleFileChange = (event) => {
  const file = event.target.files[0];
  if (file) {
    selectedFile.value = file;
    errorMessage.value = ''; // 清除错误信息
  } else {
    selectedFile.value = null;
    errorMessage.value = '请选择一个图片文件。';
  }
};

const analyzeImageHandler = async () => {
  if (!selectedFile.value) {
    errorMessage.value = '请先上传一张图片。';
    return;
  }

  isLoading.value = true;
  errorMessage.value = '';
  analysisResult.value = '';

  try {
    // 创建 FormData 对象来发送文件和其它数据
    const formData = new FormData();
    formData.append('file', selectedFile.value);
    formData.append('user_prompt', userPrompt.value);
    formData.append('max_tokens', maxTokens.value);

    // 调用 API 服务
    const responseData = await analyzeImage(formData); // 接收后端返回的完整 JSON 对象

    // 从后端返回的 JSON 对象中提取实际的分析结果
    if (responseData && responseData.image_analysis_result) {
      analysisResult.value = responseData.image_analysis_result;
    } else {
      errorMessage.value = '后端返回的分析结果格式不正确。';
      console.error('Unexpected backend response:', responseData);
    }
  } catch (error) {
    console.error('Failed to analyze image:', error);
    // 尝试从 error.response.data.detail 中获取更详细的错误信息
    errorMessage.value = error.response && error.response.data && error.response.data.detail
                         ? `图片分析失败: ${error.response.data.detail}`
                         : '图片分析失败，请检查网络或后端服务。';
  } finally {
    isLoading.value = false;
  }
};

const useResultFor3D = () => {
  if (analysisResult.value) {
    emits('set-text-description-for-3d', analysisResult.value);
    // emits('navigate', 'textTo3D'); // App.vue 会处理切换视图
  }
};
</script>

<style scoped>
/* 样式与之前版本保持一致 */
.image-analysis-container {
  padding: 20px;
  max-width: 600px;
  margin: 0 auto;
  background-color: #fff;
  border-radius: 8px;
  box-shadow: 0 2px 10px rgba(0, 0, 0, 0.05);
}

h2 {
  color: #333;
  margin-bottom: 20px;
}

.form-group {
  margin-bottom: 15px;
}

.form-group label {
  display: block;
  margin-bottom: 5px;
  font-weight: bold;
  color: #555;
}

.input-field,
.text-input {
  width: 100%;
  padding: 10px;
  border: 1px solid #ddd;
  border-radius: 4px;
  font-size: 16px;
  box-sizing: border-box;
}

.file-input {
  width: 100%;
  padding: 10px 0;
  margin-bottom: 10px;
  border: 1px solid #ddd;
  border-radius: 4px;
  box-sizing: border-box;
  background-color: #f8f8f8;
}

.selected-file-info {
  font-size: 0.9em;
  color: #666;
  margin-top: -5px;
  margin-bottom: 15px;
}

.analyze-button,
.use-for-3d-button {
  background-color: #28a745;
  color: white;
  padding: 10px 20px;
  border: none;
  border-radius: 4px;
  cursor: pointer;
  font-size: 16px;
  transition: background-color 0.3s ease;
  margin-top: 10px;
  margin-right: 10px;
}

.analyze-button:hover:not(:disabled),
.use-for-3d-button:hover:not(:disabled) {
  background-color: #218838;
}

.analyze-button:disabled {
  background-color: #cccccc;
  cursor: not-allowed;
}

.analysis-result {
  margin-top: 20px;
  padding: 15px;
  background-color: #f9f9f9;
  border: 1px solid #eee;
  border-radius: 4px;
  text-align: left;
}

.analysis-result h3 {
  margin-top: 0;
  color: #007bff;
}

.error-message {
  color: red;
  margin-top: 10px;
}
</style>