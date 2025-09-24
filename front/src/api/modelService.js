// src/api/modelService.js
import axios from 'axios';

// 假设后端运行在 8000 端口。请根据您的实际后端地址进行调整。
const API_BASE_URL = 'http://localhost:2333';

/**
 * 通过文本描述生成 3D 模型。
 * @param {string} textDescription - 模型的文本描述。
 * @param {string} modelFormat - 生成的模型格式 (例如 'glb')。
 * @returns {Promise<string>} - 返回生成的 GLB 模型的路径。
 */
export const generate3DModelFromText = async (textDescription, modelFormat = 'glb') => {
  try {
    const response = await axios.post(`${API_BASE_URL}/api/generate_3d_model_from_text`, {
      text_description: textDescription,
      model_format: modelFormat,
    });
    console.log('modelService.js: Backend raw response data:', response.data); // 你的现有日志

    let fullModelUrl = ''; // 初始化一个变量来存储最终的 URL
    
    if (response.data && response.data.model_url) {
      const modelUrlFromBackend = response.data.model_url;
      console.log('modelService.js: Extracted model_url from backend response:', modelUrlFromBackend); // 新增日志
      
      // 确保 modelUrlFromBackend 是一个有效的字符串，而不是 undefined 或 null
      if (typeof modelUrlFromBackend === 'string' && modelUrlFromBackend.startsWith('/')) {
          fullModelUrl = `http://localhost:2333${modelUrlFromBackend}`; // 拼接完整的 URL
          console.log('modelService.js: Full model URL constructed:', fullModelUrl); // 新增日志
      } else {
          console.error('modelService.js: model_url from backend is invalid:', modelUrlFromBackend);
          throw new Error('Backend returned an invalid model_url format.');
      }
    } else {
      throw new Error('Backend did not return a valid model_url.');
    }
    
    return fullModelUrl; // 返回完整的 URL
  } catch (error) {
    console.error('modelService.js: Error generating 3D model from text (in modelService):', error);
    if (axios.isAxiosError(error) && error.response && error.response.data && error.response.data.detail) {
        throw new Error(`生成模型失败: ${error.response.data.detail}`);
    } else if (error.message) {
        throw new Error(`生成模型失败: ${error.message}`);
    } else {
        throw new Error('生成模型失败，请检查网络或后端服务。');
    }
  }
};

/**
 * 调用图片分析接口，获取图片的文字描述。
 * @param {string} pictureName - 图片文件名（需放在 backend/picture 文件夹下）。
 * @param {string} userPrompt - 自定义分析指令。
 * @param {number} maxTokens - 模型最大生成 tokens 数。
 * @returns {Promise<string>} - 返回图片的文字描述。
 */
export const analyzeImage = async (formData) => {
  try {
    // 根据后端定义，这是一个 POST 请求，但参数通过 Query 传递。
    // Axios 允许通过 `params` 选项在 POST 请求中发送查询参数。
    const response = await axios.post(`${API_BASE_URL}/api/api/image-analysis`, formData);
    // 假设后端直接返回文字描述字符串，或者在 response.data.description 中。
    // 如果后端返回的是一个包含描述的 JSON 对象，例如 { "description": "..." }，
    // 则需要调整为 `response.data.description`。
    console.log('Backend response for image analysis:', response.data);
    return response.data; // 假设直接返回描述文本
  } catch (error) {
    console.error('Error analyzing image:', error.response ? error.response.data : error.message);
    throw error;
  }
};