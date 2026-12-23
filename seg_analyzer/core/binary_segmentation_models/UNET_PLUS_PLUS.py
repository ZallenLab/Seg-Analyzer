import torch
import torch.nn as nn 


class Block(nn.Module):
    def __init__(self, in_channels, out_channels):
        super().__init__()

        self.convolutional1 = nn.Conv2d(in_channels, out_channels, kernel_size = 3, padding= 1)
        self.relu = nn.ReLU()
        self.convolutional2 = nn.Conv2d(out_channels, out_channels, kernel_size = 3, padding = 1)

    def forward(self, inputs):
        conv1 = self.convolutional1(inputs)
        relu = self.relu(conv1)
        conv2 = self.convolutional2(relu)

        return conv2
    
class UNET_PLUS_PLUS(nn.Module):
    def __init__(self):
        super().__init__()

        self.pool = nn.MaxPool2d((2,2))

        self.x_00_block = Block(1, 8)
        self.x_10_block = Block(8, 16)
        self.x_20_block = Block(16, 32)
        self.x_30_block = Block(32, 64)
        self.x_40_block = Block(64, 128)
        self.x_50_block = Block(128, 256)

        self.bottleneck = Block(256, 512)
        
        #Column 1
        self.x_01_block = Block(16, 8)
        self.x_10_upconvolution = nn.ConvTranspose2d(16,8,2,2)  

        self.x_11_block = Block(32, 16)
        self.x_20_upconvolution = nn.ConvTranspose2d(32,16,2,2)  

        self.x_21_block = Block(64, 32)
        self.x_30_upconvolution = nn.ConvTranspose2d(64,32,2,2)

        self.x_31_block = Block(128, 64)
        self.x_40_upconvolution = nn.ConvTranspose2d(128, 64, 2, 2)

        self.x_41_block = Block(256, 128)
        self.x_50_upconvolution = nn.ConvTranspose2d(256, 128, 2, 2)

        self.x_51_block = Block(512, 256)
        self.bottleneck_upconvolution = nn.ConvTranspose2d(512, 256, 2, 2)

        #Column 2
        self.x_02_block = Block(24, 8)
        self.x_11_upconvolution = nn.ConvTranspose2d(16, 8, 2, 2)

        self.x_12_block = Block(48, 16)
        self.x_21_upconvolution = nn.ConvTranspose2d(32, 16, 2, 2)

        self.x_22_block = Block(96, 32)
        self.x_31_upconvolution = nn.ConvTranspose2d(64, 32, 2, 2)

        self.x_32_block = Block(192, 64)
        self.x_41_upconvolution = nn.ConvTranspose2d(128, 64, 2, 2)

        self.x_42_block = Block(384, 128)
        self.x_51_upconvolution = nn.ConvTranspose2d(256, 128, 2, 2)

        #Column 3
        self.x_03_block = Block(32, 8)
        self.x_12_upconvolution = nn.ConvTranspose2d(16, 8, 2, 2)

        self.x_13_block = Block(64, 16)
        self.x_22_upconvolution = nn.ConvTranspose2d(32, 16, 2, 2)

        self.x_23_block = Block(128, 32)
        self.x_32_upconvolution = nn.ConvTranspose2d(64, 32, 2, 2)

        self.x_33_block = Block(256, 64)
        self.x_42_upconvolution = nn.ConvTranspose2d(128, 64, 2, 2)

        #Column 4
        self.x_04_block = Block(40, 8)
        self.x_13_upconvolution = nn.ConvTranspose2d(16, 8, 2, 2)

        self.x_14_block = Block(80, 16)
        self.x_23_upconvolution = nn.ConvTranspose2d(32, 16, 2, 2)

        self.x_24_block = Block(160, 32)
        self.x_33_upconvolution = nn.ConvTranspose2d(64, 32, 2, 2)

        #Column 5
        self.x_05_block = Block(48, 8)
        self.x_14_upconvolution = nn.ConvTranspose2d(16, 8, 2, 2)

        self.x_15_block = Block(96, 16)
        self.x_24_upconvolution = nn.ConvTranspose2d(32, 16, 2, 2)

        #Column 6
        self.x_06_block = Block(56, 8)
        self.x_15_upconvolution = nn.ConvTranspose2d(16, 8, 2, 2)

        self.last_conv = nn.Conv2d(8, 1, 1)
        self.outputs = nn.Sigmoid()

    def forward(self, inputs):
        x_00 = self.x_00_block(inputs)
        x_10 = self.x_10_block(self.pool(x_00))
        x_20 = self.x_20_block(self.pool(x_10))
        x_30 = self.x_30_block(self.pool(x_20))
        x_40 = self.x_40_block(self.pool(x_30))
        x_50 = self.x_50_block(self.pool(x_40))
        
        bottlenecked = self.bottleneck(self.pool(x_50)) 

        #Column 1
        x_01 = self.x_01_block(torch.cat([x_00, self.x_10_upconvolution(x_10)], axis = 1))
        x_11 = self.x_11_block(torch.cat([x_10, self.x_20_upconvolution(x_20)], axis = 1))
        x_21 = self.x_21_block(torch.cat([x_20, self.x_30_upconvolution(x_30)], axis = 1))
        x_31 = self.x_31_block(torch.cat([x_30, self.x_40_upconvolution(x_40)], axis = 1))
        x_41 = self.x_41_block(torch.cat([x_40, self.x_50_upconvolution(x_50)], axis = 1))
        x_51 = self.x_51_block(torch.cat([x_50, self.bottleneck_upconvolution(bottlenecked)],  axis = 1)) 

        #Column 2
        x_02 = self.x_02_block(torch.cat([x_00, x_01, self.x_11_upconvolution(x_11)], axis = 1))
        x_12 = self.x_12_block(torch.cat([x_10, x_11, self.x_21_upconvolution(x_21)], axis = 1))
        x_22 = self.x_22_block(torch.cat([x_20, x_21, self.x_31_upconvolution(x_31)], axis = 1))
        x_32 = self.x_32_block(torch.cat([x_30, x_31, self.x_41_upconvolution(x_41)], axis = 1))
        x_42 = self.x_42_block(torch.cat([x_40, x_41, self.x_51_upconvolution(x_51)], axis = 1))
        
        #Column 3
        x_03 = self.x_03_block(torch.cat([x_00, x_01, x_02, self.x_12_upconvolution(x_12)], axis = 1))
        x_13 = self.x_13_block(torch.cat([x_10, x_11, x_12, self.x_22_upconvolution(x_22)], axis = 1))
        x_23 = self.x_23_block(torch.cat([x_20, x_21, x_22, self.x_32_upconvolution(x_32)], axis = 1))
        x_33 = self.x_33_block(torch.cat([x_30, x_31, x_32, self.x_42_upconvolution(x_42)], axis = 1))

        #Column 4
        x_04 = self.x_04_block(torch.cat([x_00, x_01, x_02, x_03, self.x_13_upconvolution(x_13)], axis = 1))
        x_14 = self.x_14_block(torch.cat([x_10, x_11, x_12, x_13, self.x_23_upconvolution(x_23)], axis = 1))
        x_24 = self.x_24_block(torch.cat([x_20, x_21, x_22, x_23, self.x_33_upconvolution(x_33)], axis = 1))

        #Column 5
        x_05 = self.x_05_block(torch.cat([x_00, x_01, x_02, x_03, x_04, self.x_14_upconvolution(x_14)], axis = 1))
        x_15 = self.x_15_block(torch.cat([x_10, x_11, x_12, x_13, x_14, self.x_24_upconvolution(x_24)], axis = 1))

        #Column 6
        x_06 = self.x_06_block(torch.cat([x_00, x_01, x_02, x_03, x_04, x_05, self.x_15_upconvolution(x_15)], axis = 1))
        
        last_conv = self.last_conv(x_06)
        outputs = self.outputs(last_conv)

        return outputs
